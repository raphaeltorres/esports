COPY esports.bets(id, bet_selection_type, ip_address, country, bet_amount, odds, other_odds, exchange_rate, odds_style, event_name, competition_name, game_type_name, partner_name, game_market_name, competition_short_name, event_datetime,event_id, ticket_type,partner_code, member_code,member_remarks,account_category_name, account_category_color_code, result, currency, winnings, partner_account, odds_id, partner_id, game_type_id, combo_bet_id, member_status, handicap, status, virtual, combo_status, combo_bet_status, cancel_date, cancel_reason, settlement_date_created, date_created, created_at) TO '/tmp/bets.csv' WITH NULL='<NULL>';

DROP TABLE esports.bets;
CREATE TABLE esports.bets (
    id text,
    ip_address text,
    country text,
    event_name text,
    competition_name text,
    game_type_name text,
    partner_name text,
    game_market_name text,
    competition_short_name text,
    partner_code text,
    member_code text,
    partner_id int,
    game_type_id int,
    date_created timestamp,
    account_category_color_code text,
    account_category_name text,
    bet_amount float,
    bet_selection_type text,
    cancel_date timestamp,
    cancel_reason text,
    combo_bet_id text,
    combo_bet_status int,
    combo_status boolean,
    created_at timeuuid,
    currency text,
    event_datetime timestamp,
    event_id int,
    exchange_rate float,
    handicap float,
    member_remarks text,
    member_status text,
    odds float,
    odds_id int,
    odds_style text,
    other_odds float,
    partner_account int,
    result text,
    settlement_date_created timestamp,
    status text,
    ticket_type text,
    virtual boolean,
    winnings float,
    PRIMARY KEY (id, ip_address, country, event_name, competition_name, game_type_name, partner_name, game_market_name, competition_short_name, partner_code, member_code, partner_id, game_type_id, date_created)
) WITH CLUSTERING ORDER BY (ip_address ASC, country ASC, event_name ASC, competition_name ASC, game_type_name ASC, partner_name ASC, game_market_name ASC, competition_short_name ASC, partner_code ASC, member_code ASC, partner_id ASC, game_type_id ASC, date_created DESC)
    AND bloom_filter_fp_chance = 0.01
    AND caching = {'keys': 'ALL', 'rows_per_partition': 'NONE'}
    AND comment = ''
    AND compaction = {'class': 'org.apache.cassandra.db.compaction.SizeTieredCompactionStrategy', 'max_threshold': '32', 'min_threshold': '4'}
    AND compression = {'chunk_length_in_kb': '64', 'class': 'org.apache.cassandra.io.compress.LZ4Compressor'}
    AND crc_check_chance = 1.0
    AND dclocal_read_repair_chance = 0.1
    AND default_time_to_live = 0
    AND gc_grace_seconds = 60
    AND max_index_interval = 2048
    AND memtable_flush_period_in_ms = 0
    AND min_index_interval = 128
    AND read_repair_chance = 0.0
    AND speculative_retry = '99PERCENTILE';
CREATE INDEX bets_game_type_id_idx ON esports.bets (game_type_id);
CREATE INDEX bets_game_market_name_idx ON esports.bets (game_market_name);
CREATE INDEX bets_combo_bet_id_idx ON esports.bets (combo_bet_id);
CREATE INDEX bets_combo_status_idx ON esports.bets (combo_status);
CREATE INDEX bets_event_name_idx ON esports.bets (event_name);
CREATE INDEX bets_member_code_idx ON esports.bets (member_code);
CREATE INDEX bets_odds_id_idx ON esports.bets (odds_id);
CREATE INDEX bets_partner_id_idx ON esports.bets (partner_id);
CREATE INDEX bets_competition_name_idx ON esports.bets (competition_name);
CREATE INDEX bets_partner_code_idx ON esports.bets (partner_code);
CREATE INDEX bets_date_created_idx ON esports.bets (date_created);
CREATE INDEX bets_competition_short_name_idx ON esports.bets (competition_short_name);
CREATE INDEX bets_event_id_idx ON esports.bets (event_id);
CREATE INDEX bets_partner_account_idx ON esports.bets (partner_account);
CREATE INDEX bets_status_idx ON esports.bets (status);
CREATE INDEX bets_partner_name_idx ON esports.bets (partner_name);
CREATE INDEX bets_game_type_name_idx ON esports.bets (game_type_name);

COPY esports.bets(id, bet_selection_type, ip_address, country, bet_amount, odds, other_odds, exchange_rate, odds_style, event_name, competition_name, game_type_name, partner_name, game_market_name, competition_short_name, event_datetime,event_id, ticket_type,partner_code, member_code,member_remarks,account_category_name, account_category_color_code, result, currency, winnings, partner_account, odds_id, partner_id, game_type_id, combo_bet_id, member_status, handicap, status, virtual, combo_status, combo_bet_status, cancel_date, cancel_reason, settlement_date_created, date_created, created_at)
FROM '/tmp/bets.csv' WITH NULL='<NULL>' AND NUMPROCESSES=2;



COPY esports.combo_bets(id, date_created, cancel_date, combo_amount, combo_odds, created_at, currency, result, settlement_date_created, status, winnings)
TO '/tmp/combo_bets.csv' WITH NULL='<NULL>';

DROP TABLE esports.combo_bets;
CREATE TABLE esports.combo_bets (
    id text,
    date_created timestamp,
    cancel_date timestamp,
    combo_amount float,
    combo_odds float,
    created_at timeuuid,
    currency text,
    partner_account int,
    result text,
    settlement_date_created timestamp,
    status text,
    winnings float,
    PRIMARY KEY (id, date_created)
) WITH CLUSTERING ORDER BY (date_created DESC)
    AND bloom_filter_fp_chance = 0.01
    AND caching = {'keys': 'ALL', 'rows_per_partition': 'NONE'}
    AND comment = ''
    AND compaction = {'class': 'org.apache.cassandra.db.compaction.SizeTieredCompactionStrategy', 'max_threshold': '32', 'min_threshold': '4'}
    AND compression = {'chunk_length_in_kb': '64', 'class': 'org.apache.cassandra.io.compress.LZ4Compressor'}
    AND crc_check_chance = 1.0
    AND dclocal_read_repair_chance = 0.1
    AND default_time_to_live = 0
    AND gc_grace_seconds = 60
    AND max_index_interval = 2048
    AND memtable_flush_period_in_ms = 0
    AND min_index_interval = 128
    AND read_repair_chance = 0.0
    AND speculative_retry = '99PERCENTILE';
CREATE INDEX combo_bets_partner_account_idx ON esports.combo_bets (partner_account);
CREATE INDEX combo_bets_date_created_idx ON esports.combo_bets (date_created);
CREATE INDEX combo_bets_status_idx ON esports.combo_bets (status);

COPY esports.combo_bets(id, date_created, cancel_date, combo_amount, combo_odds, created_at, currency, result, settlement_date_created, status, winnings)
FROM '/tmp/combo_bets.csv' WITH NULL='<NULL>' AND NUMPROCESSES=2;

