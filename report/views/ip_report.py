import re
from typing import Any, Dict, Iterator, List

from django.db import connections
from django.db.models import Count, Max, Q, OuterRef, Subquery
from rest_framework import viewsets
from rest_framework.response import Response

from partner.models import PartnerAccount, PartnerMemberLog
from report.serializers.ip_report import IPReportSerializer


class IPReportViewSet(viewsets.ViewSet):
    def list(self, request):
        where_condition_list = []
        where_values = []
        if 'ip_address' in request.query_params:
            where_condition_list.append(" pml.ip_address=%s ")
            where_values.append(
                request.query_params.get('ip_address')
            )
        else:
            where_condition_list.append(
                ' pml.ip_address not in (%s, %s)'
            )
            where_values += ['0.0.0.0', '']
        if 'member_code' in request.query_params:
            where_condition_list.append(" pml.member_code=%s ")
            where_values.append(
                request.query_params.get('member_code')
            )

        where = ('WHERE ' + ' AND '.join(where_condition_list)) \
            if where_condition_list else ''

        with connections['default'].cursor() as cursor1, \
                connections['default'].cursor() as cursor2, \
                connections['default'].cursor() as cursor3:
            self._cursor2 = cursor2
            self._cursor3 = cursor3
            sql_query = """
                SELECT
                    pml.partner_id AS partner_id,
                    pml.member_code AS member_code,
                    MAX(pa.registered_ip_address) AS registered_ip_address
                FROM partner_member_log pml
                JOIN partner_account pa ON
                    pml.partner_id=pa.partner_account_id
                    AND pml.member_code=pa.member_code
                {where}
                GROUP BY
                    pml.partner_id,
                    pml.member_code
            """.format(where=where)
            cursor1.execute(sql_query, where_values)
            columns = [col[0] for col in cursor1.description]
            resultset = (
                dict(zip(columns, row))
                for row in cursor1.fetchall()
            )

            data = (
                {
                    'member_code': row['member_code'],
                    'registered_ip_address': row['registered_ip_address'],
                    'ip_address': self._get_logged_ip_address(
                        row['partner_id'],
                        row['member_code']
                    )
                } for row in resultset
            )

            serializer = IPReportSerializer(data, many=True)
            return Response(serializer.data)

    def _get_logged_ip_address(
            self,
            partner_id: int,
            member_code: str
    ) -> Iterator[Dict[Any, Any]]:
        # queryset = PartnerMemberLog.objects.filter(
        #     partner_id=partner_id,
        #     member_code=member_code
        # ).exclude(ip_address='0.0.0.0')
        # queryset = queryset.values(
        #     'partner_id',
        #     'member_code',
        #     'ip_address',
        # ).annotate(latest_log_datetime=Max('log_datetime'))
        sql_query = """
            SELECT
                MAX(id) as id,
                partner_id,
                member_code,
                ip_address,
                MAX(log_datetime) AS log_datetime
            FROM partner_member_log
            WHERE
                partner_id = %s
                AND member_code = %s
                AND ip_address NOT IN ('', '0.0.0.0')
            GROUP BY
                partner_id,
                member_code,
                ip_address
            ORDER BY
                partner_id,
                member_code,
                ip_address
            ;
        """

        self._cursor2.execute(sql_query, [partner_id, member_code])
        columns = [col[0] for col in self._cursor2.description]
        rows = (
            dict(zip(columns, row))
            for row in self._cursor2.fetchall()
        )

        return [
            {
                'ip_address': row['ip_address'],
                'log_datetime': row['log_datetime'],
                'similar_ip_address': self._get_similar_ip_address(
                    row['partner_id'],
                    row['member_code'],
                    row['ip_address']
                )
            } for row in rows
        ]

    def _get_similar_ip_address(
            self,
            partner_id: int,
            member_code: str,
            ip_address: str
    ) -> List[Dict[Any, Any]]:
        ip_address_prefix = self._get_ip_address_prefix(ip_address)
        if not ip_address_prefix:
            return iter(())

        sql_query = """
            SELECT
                f_pml.*,
                pa.registered_ip_address AS registered_ip_address
            FROM (
                SELECT
                    pml.partner_id AS partner_id,
                    pml.member_code AS member_code,
                    pml.ip_address AS ip_address,
                    MAX(pml.log_datetime) AS log_datetime
                FROM partner_member_log pml
                WHERE
                    pml.member_code <> '{member_code}'
                    AND pml.ip_address
                        LIKE CONCAT('{ip_address_prefix}', '%')
                GROUP BY
                    pml.partner_id,
                    pml.member_code,
                    pml.ip_address
                UNION
                SELECT
                    pml.partner_id AS partner_id,
                    pml.member_code AS member_code,
                    pml.ip_address AS ip_address,
                    MAX(pml.log_datetime) AS log_datetime
                FROM partner_member_log pml
                WHERE
                    pml.partner_id <> '{partner_id}'
                    AND pml.ip_address
                        LIKE CONCAT('{ip_address_prefix}', '%')
                GROUP BY
                    pml.partner_id,
                    pml.member_code,
                    pml.ip_address
            ) f_pml
            LEFT JOIN partner_account pa ON
                pa.partner_account_id = f_pml.partner_id
                AND pa.member_code = f_pml.member_code
            ORDER BY
                f_pml.partner_id,
                f_pml.member_code
            ;
        """.format(
            partner_id=partner_id,
            member_code=member_code,
            ip_address_prefix=ip_address_prefix
        )
        self._cursor3.execute(sql_query)
        columns = [col[0] for col in self._cursor3.description]
        rows = (
            dict(zip(columns, row))
            for row in self._cursor3.fetchall()
        )

        similar = []
        for row in rows:
            if (
                    not similar
                    or similar[-1]['partner_id'] != row['partner_id']
                    or similar[-1]['member_code'] != row['member_code']
            ):
                similar.append(
                    {
                        'partner_id': row['partner_id'],
                        'member_code': row['member_code'],
                        'registered_ip_address': row['registered_ip_address'],
                        'ip_address': []
                    }
                )

            similar[-1]['ip_address'].append(
                {
                    'log_datetime': row['log_datetime'],
                    'ip_address': row['ip_address']
                }
            )

        return similar

    def _get_ip_address_prefix(self, ip_address: str) -> str:
        regex_list = re.findall(
            r'^[\d]{1,3}\.[\d]{1,3}\.[\d]{1,3}\.',
            ip_address
        )
        if regex_list:
            return regex_list[0]

        try_ipv6_list = ip_address.split(":")
        if try_ipv6_list:
            return ':'.join(try_ipv6_list[0:-1])

        return ''
