from rest_framework.views import exception_handler

def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)
    res = {}

    if response is not None:
        if response.status_code != 200:
            if 'detail' in response.data:
                response.data['errors'] = response.data['detail']
                response.data.pop('detail')
            else:
                for_remove_keys = []
                for k,v in response.data.items():
                    print(k,v)
                    if isinstance(response.data[k], list):
                        res[k] = response.data[k]
                        for_remove_keys.append(k)
                    else:
                        res['detail'] = []
                        res['detail'].append(v)
                        # res.update(v)
                        # response.data.pop(k)
                for key in for_remove_keys:
                    response.data.pop(key)
                response.data['errors'] = res

    return response
