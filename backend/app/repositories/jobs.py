def save(db, job, result):
    db.execute(
        """INSERT INTO jobs VALUES(?,?,datetime('now','localtime'),?)
                ON CONFLICT(id) DO UPDATE SET stamp=excluded.stamp,stage=excluded.stage""",
        (job, result["topic"], result["next"]),
    )
    db.commit()


def initialize(db):
    db.execute(
        "CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,topic TEXT,stamp TEXT,stage TEXT)"
    )
