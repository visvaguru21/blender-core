import urllib.request, json

code = '''
import adsk.core
app = adsk.core.Application.get()
app.log("SUCCESS: The CustomEvent is firing perfectly! Hello from the main thread!")
'''

req = urllib.request.Request(
    'http://localhost:8080',
    data=json.dumps({'tool': 'exec', 'params': {'code': code}}).encode('utf-8'),
    headers={'Content-Type': 'application/json'}
)
try:
    resp = urllib.request.urlopen(req, timeout=60)
    print("Response from safe Fusion 360 Server:", resp.read().decode('utf-8'))
except Exception as err:
    print("Error:", str(err))
