from esports_app.models import Config


def get_odds_spider_bot_config_by_url(url: str):
    config_dict = Config.get_value_dict('odds_spider_bot_config', {})
    provider_config = {}
    for _, value in config_dict.items():
        if 'token_identifier' not in value:
            continue

        found = False
        for token in value['token_identifier']:
            if token in url:
                found = True
                break
        if found:
            provider_config = value
            break

    if 'browser' not in provider_config:
        provider_config['browser'] = 'firefox'

    if 'use_proxy' not in provider_config:
        provider_config['use_proxy'] = False

    return provider_config

def get_odds_spider_bot_config_by_provider(provider: str):
    config_dict = Config.get_value_dict('odds_spider_bot_config', {})
    provider_config = {}
    for key, value in config_dict.items():
        if provider == key:
            provider_config = value
            break

    if 'browser' not in provider_config:
        provider_config['browser'] = 'firefox'

    if 'use_proxy' not in provider_config:
        provider_config['use_proxy'] = False

    return provider_config
