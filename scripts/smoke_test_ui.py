import requests
urls=['http://127.0.0.1:8001/','http://127.0.0.1:8001/accounts/login/','http://127.0.0.1:8001/accounts/register/','http://127.0.0.1:8001/dashboard/admin/']
for u in urls:
    try:
        r=requests.get(u, allow_redirects=True, timeout=5)
        print('URL:',u)
        print('Status:',r.status_code)
        print('Final URL:',r.url)
        print('Preview:',r.text[:200].replace('\n',' '))
        print('-'*60)
    except Exception as e:
        print('URL:',u,'ERROR',e)
