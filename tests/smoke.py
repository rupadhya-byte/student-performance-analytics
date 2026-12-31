"""Run from the project root with python -m tests.smoke."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from tests import auth_client
import json
import sqlite3
import time

import numpy as np
import pandas as pd
import uvicorn
from backend import main


def smoke(account):
    workbook = BytesIO()
    pd.DataFrame({"x": [1, 3]}).to_excel(workbook, engine="openpyxl", index=False)
    assert np.mean(pd.read_excel(workbook, engine="openpyxl").x) == 2
    print("Excel round trip and numerical mean passed")
    server = uvicorn.Server(uvicorn.Config(main.app, host="127.0.0.1", port=0, access_log=False))
    worker = Thread(target=server.run, daemon=True)
    worker.start()
    try:
        for _ in range(200):
            if server.started:
                break
            time.sleep(.05)
        assert server.started
        port = server.servers[0].sockets[0].getsockname()[1]
        base = f"http://127.0.0.1:{port}"
        with auth_client.login(base, account).open(base + "/api/health", timeout=5) as response:
            assert json.load(response) == {"database": "connected", "status": "ok"}
        html = auth_client.page(base, account, "/")
        assert b"FastAPI and SQLite connected. Chart.js loaded." in html
        print("Browser, API, Chart.js and SQLite passed")
    finally:
        server.should_exit = True
        worker.join(10)


if __name__ == "__main__":
    with TemporaryDirectory(dir=main.ROOT) as folder:
        main.DATABASE = Path(folder) / "test.sqlite3"
        account = auth_client.credentials()
        smoke(account)
        db = sqlite3.connect(main.DATABASE)
        db.execute("INSERT INTO app_metadata VALUES ('test','retained')")
        db.commit()
        db.close()
        smoke(account)
        db = sqlite3.connect(main.DATABASE)
        assert db.execute("SELECT value FROM app_metadata WHERE key='test'").fetchone() == ("retained",)
        db.close()
        print("Persistence across restart passed")
