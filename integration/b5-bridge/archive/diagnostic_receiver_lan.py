import socket

HOST = "0.0.0.0"  # bind all interfaces - this must be reachable from the LAN, not just loopback
PORT = 8900
EXPECTED = b"SEVENTHSENSE_B5A_LAN_PING_V1"
ACCEPT_TIMEOUT_S = 180

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as srv:
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((HOST, PORT))
    srv.listen(1)
    srv.settimeout(ACCEPT_TIMEOUT_S)
    print(f"B5A_LAN_LISTENER waiting on {HOST}:{PORT}", flush=True)

    try:
        conn, addr = srv.accept()
    except socket.timeout:
        print(f"B5A_LAN_LISTENER RESULT FAIL reason=no_connection_within_{ACCEPT_TIMEOUT_S}s", flush=True)
        raise SystemExit(1)

    print(f"B5A_LAN_LISTENER connection from {addr}", flush=True)

    chunks = []
    with conn:
        while True:
            chunk = conn.recv(4096)
            if not chunk:
                break
            chunks.append(chunk)
        data = b"".join(chunks)
        try:
            conn.sendall(b"ACK")
        except OSError:
            pass

print(f"B5A_LAN_LISTENER received bytes={data!r}", flush=True)
if data == EXPECTED:
    print("B5A_LAN_LISTENER RESULT PASS", flush=True)
else:
    print("B5A_LAN_LISTENER RESULT FAIL reason=payload_mismatch", flush=True)
