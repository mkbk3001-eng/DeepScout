import os

if __name__ == "__main__" and os.getenv("LEGACY_HTTP") != "1":
    from backend.app.main import start

    start()
elif __name__ == "__main__":
    from backend.app.legacy.application import action
    from backend.app.legacy.http import serve
    from backend.app.legacy.workflow import run
    from backend.app.services import research as engine

    serve(8312, action, run, engine.command)
