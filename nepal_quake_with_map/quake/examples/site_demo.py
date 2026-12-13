"""Add the Nepal lake-quake website to your own program. Run: python examples/site_demo.py"""
import nepal_quake as nq

# --- Option 1: one call. Live monitor + website, blocks until Ctrl+C. ---
# nq.run(port=8000, db_path="quakes.db")

# --- Option 2: keep your program in control (callbacks + website together) ---
if __name__ == "__main__":
    mon = nq.QuakeMonitor(on_lake=lambda q, a: print("ALERT", a.level_name, a.lake.name),
                          db_path="quakes.db").start()
    site = mon.serve(port=8000)                 # background thread; site.url, site.shutdown()
    print("open", site.url)
    input("press Enter to stop\n")
    site.shutdown(); mon.stop()

# --- Option 3: inside Flask (or any WSGI host: gunicorn, waitress, Django, ...) ---
#   from werkzeug.middleware.dispatcher import DispatcherMiddleware
#   mon = nq.QuakeMonitor(db_path="quakes.db").start()
#   flask_app.wsgi_app = DispatcherMiddleware(flask_app.wsgi_app, {"/quakes": mon.wsgi_app()})
# Standalone:  gunicorn "mymodule:mon.wsgi_app()"   (the page uses absolute /api and /static paths,
# so mount it at the site root, or on its own host/port, not under a sub-path.)
