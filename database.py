import sqlite3, time

class Database:
    def __init__(self, path="whale_ai.sqlite3"):
        self.path = path
        with self.connect() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS wallets(
                address TEXT PRIMARY KEY, label TEXT NOT NULL, enabled INTEGER NOT NULL DEFAULT 1)""")
            c.execute("""CREATE TABLE IF NOT EXISTS snapshots(
                address TEXT NOT NULL, coin TEXT NOT NULL, side TEXT NOT NULL,
                size REAL NOT NULL, value REAL NOT NULL, leverage TEXT, pnl REAL,
                updated_at INTEGER NOT NULL, PRIMARY KEY(address, coin))""")
            c.execute("""CREATE TABLE IF NOT EXISTS events(
                id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER NOT NULL,
                address TEXT NOT NULL, label TEXT NOT NULL, coin TEXT NOT NULL,
                event TEXT NOT NULL, side TEXT NOT NULL, value REAL NOT NULL,
                leverage TEXT, pnl TEXT)""")

    def connect(self):
        c = sqlite3.connect(self.path, timeout=20)
        c.row_factory = sqlite3.Row
        return c

    def add_wallet(self, address, label):
        with self.connect() as c:
            c.execute("INSERT INTO wallets(address,label) VALUES(?,?) ON CONFLICT(address) DO UPDATE SET label=excluded.label, enabled=1", (address,label))

    def remove_wallet(self, address):
        with self.connect() as c:
            c.execute("UPDATE wallets SET enabled=0 WHERE address=?", (address,))

    def wallets(self):
        with self.connect() as c:
            return [(r["address"], r["label"]) for r in c.execute("SELECT address,label FROM wallets WHERE enabled=1 ORDER BY label")]

    def snapshots(self, address):
        with self.connect() as c:
            return {r["coin"]: dict(r) for r in c.execute("SELECT * FROM snapshots WHERE address=?", (address,))}

    def save_snapshot(self, address, coin, side, size, value, leverage, pnl):
        with self.connect() as c:
            c.execute("""INSERT INTO snapshots VALUES(?,?,?,?,?,?,?,?)
                ON CONFLICT(address,coin) DO UPDATE SET side=excluded.side,size=excluded.size,
                value=excluded.value,leverage=excluded.leverage,pnl=excluded.pnl,updated_at=excluded.updated_at""",
                (address,coin,side,size,value,leverage,pnl,int(time.time())))

    def delete_snapshot(self, address, coin):
        with self.connect() as c:
            c.execute("DELETE FROM snapshots WHERE address=? AND coin=?", (address,coin))

    def add_event(self, address, label, coin, event, side, value, leverage, pnl):
        with self.connect() as c:
            c.execute("INSERT INTO events(ts,address,label,coin,event,side,value,leverage,pnl) VALUES(?,?,?,?,?,?,?,?,?)",
                (int(time.time()),address,label,coin,event,side,value,leverage,pnl))

    def history(self, address=None, limit=12):
        with self.connect() as c:
            if address:
                rows = c.execute("SELECT ts,address,label,coin,event,side,value,leverage,pnl FROM events WHERE address=? ORDER BY id DESC LIMIT ?",(address,limit))
            else:
                rows = c.execute("SELECT ts,address,label,coin,event,side,value,leverage,pnl FROM events ORDER BY id DESC LIMIT ?",(limit,))
            return [(r["ts"],r["address"],r["label"],r["coin"],r["event"],r["side"],r["value"],r["leverage"],r["pnl"]) for r in rows]
