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
        q_member_code = request.query_params.get('member_code')
        q_ip_address = request.query_params.get('ip_address')

        where_query_list = []
        where_value_list = []
        ip_report = {}

        if q_member_code:
            where_query_list.append("member_code = %s")
            where_value_list.append(q_member_code)
        if q_ip_address:
            where_query_list.append("ip_address = %s")
            where_value_list.append(q_ip_address)

        with connections['default'].cursor() as cursor:
            sql_query = """
                SELECT
                    member_code,
                    ip_address
                FROM
                    partner_member_log
                {where}
                ;
            """.format(
                where=(
                    ("WHERE " + " AND ".join(where_query_list))
                    if where_query_list else ""
                )
            )

            cursor.execute(sql_query, where_value_list)
            
            for row in cursor.fetchall():
                raw = dict(zip([col[0] for col in cursor.description], row))
                ip_address = raw.get('ip_address')
                if ip_address not in ip_report:
                    ip_report[ip_address] = {
                        'member_code' : raw.get('member_code'),
                        'ip_address' : raw.get('ip_address'),
                        'count' : 1
                    }
                else:
                    ip_report[ip_address]['count'] = ip_report[ip_address]['count'] + 1

            return Response([ip_report[rw] for rw in ip_report])

    def list1(self, request):
        q_member_code = request.query_params.get('member_code')
        q_ip_address = request.query_params.get('ip_address')

        where_query_list = []
        where_value_list = []
        if q_member_code:
            where_query_list.append("member_code = %s")
            where_value_list.append(q_member_code)
        if q_ip_address:
            where_query_list.append("ip_address = %s")
            where_value_list.append(q_ip_address)

        with connections['default'].cursor() as cursor:
            sql_query = """
                SELECT
                    member_code,
                    ip_address,
                    COUNT(DISTINCT(token)) as 'count'
                FROM
                    partner_member_log
                {where}
                GROUP BY
                    member_code,
                    ip_address
                ;
            """.format(
                where=(
                    ("WHERE " + " AND ".join(where_query_list))
                    if where_query_list else ""
                )
            )

            cursor.execute(sql_query, where_value_list)
            columns = [col[0] for col in cursor.description]
            rows = (
                dict(zip(columns, row))
                for row in cursor.fetchall()
            )

            serializer = IPReportSerializer(rows, many=True)
            return Response(serializer.data)
