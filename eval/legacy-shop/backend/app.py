from flask import Flask

import auth
import config
import customers
import db
import orders
import reports


def create_app():
    app = Flask(__name__, static_folder="../frontend", static_url_path="")
    app.teardown_appcontext(db.close_db)
    app.register_blueprint(auth.bp)
    app.register_blueprint(customers.bp)
    app.register_blueprint(orders.bp)
    if config.ENABLE_REPORTS:
        app.register_blueprint(reports.bp)
    return app


if __name__ == "__main__":
    db.init_db()
    create_app().run(port=5000)
