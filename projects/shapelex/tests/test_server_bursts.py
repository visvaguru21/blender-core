"""Real loopback connections must survive a short accept delay during image bursts."""
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path
import socket,sys,tempfile,threading,unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from serve import ShapeLexHandler,ShapeLexServer

class ServerBurstTests(unittest.TestCase):
    def burst(self,backlog):
        release=threading.Event()
        class PausedAccept(ShapeLexServer):
            request_queue_size=backlog
            def get_request(self):
                release.wait(5)
                return super().get_request()
        class QuietHandler(ShapeLexHandler):
            def log_message(self,*args):pass
        with tempfile.TemporaryDirectory() as directory:
            payload=b'shapelex-image-burst-regression'
            (Path(directory)/'image.bin').write_bytes(payload)
            server=PausedAccept(('127.0.0.1',0),partial(QuietHandler,directory=directory))
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            sockets=[];failures=0
            def connect(_):
                try:return socket.create_connection(server.server_address,timeout=.75)
                except OSError:return None
            try:
                with ThreadPoolExecutor(max_workers=32) as pool:
                    for connection in pool.map(connect,range(32)):
                        if connection is None:failures+=1
                        else:sockets.append(connection)
                release.set()
                for connection in sockets:
                    try:
                        connection.settimeout(5)
                        connection.sendall(b'GET /image.bin HTTP/1.0\r\nHost: localhost\r\n\r\n')
                        response=b''
                        while chunk:=connection.recv(4096):response+=chunk
                        if not response:
                            failures+=1
                            continue
                        self.assertIn(b' 200 ',response.split(b'\r\n',1)[0])
                        self.assertEqual(response.split(b'\r\n\r\n',1)[1],payload)
                    except OSError:
                        # A full legacy queue may reset after connect() succeeds.
                        failures+=1
            finally:
                release.set()
                for connection in sockets:connection.close()
                server.shutdown();server.server_close();thread.join(5)
            return failures

    def test_image_burst_survives_a_brief_accept_delay(self):
        self.assertEqual(self.burst(ShapeLexServer.request_queue_size),0)

    def test_legacy_five_connection_queue_exposes_the_failure(self):
        self.assertGreater(self.burst(5),0)
