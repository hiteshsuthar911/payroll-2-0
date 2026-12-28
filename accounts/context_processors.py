import json
from .india_data import STATE_DISTRICTS


def india_address_data(request):
    return {
        'STATE_DISTRICTS_JSON': json.dumps(STATE_DISTRICTS),
    }
