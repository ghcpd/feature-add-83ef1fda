"""Synthetic tests for class-based view patching regression.

When creating a view with ``View.as_view`` and then replacing the
``view_class`` attribute on the resulting view function, the replacement
class must be used for instantiation on every request. This is the
documented pattern for testing and debugging class-based views.
"""

import flask
import flask.views


def _make_app():
    app = flask.Flask("test")
    app.config["TESTING"] = True
    return app


def test_view_class_patching_dispatches_replacement():
    """Replacing ``view.view_class`` after ``as_view`` should cause
    the view function to instantiate the *replacement* class, not the
    original one."""
    app = _make_app()

    class Original(flask.views.MethodView):
        def get(self):
            return "ORIGINAL"

    class Replacement(Original):
        def get(self):
            return "REPLACED"

    view = Original.as_view("index")
    view.view_class = Replacement
    app.add_url_rule("/", view_func=view)

    with app.test_client() as c:
        rv = c.get("/")
        assert rv.data == b"REPLACED", (
            f"Expected the replacement class to handle the request, "
            f"got {rv.data!r}"
        )


def test_view_class_patching_post():
    """Same as above but for POST dispatch."""
    app = _make_app()

    class Original(flask.views.MethodView):
        def post(self):
            raise RuntimeError("should not be called")

    class Patched(Original):
        def post(self):
            return "PATCHED_POST"

    view = Original.as_view("submit")
    view.view_class = Patched
    app.add_url_rule("/submit", view_func=view)

    with app.test_client() as c:
        rv = c.post("/submit")
        assert rv.status_code == 200
        assert rv.data == b"PATCHED_POST"


def test_view_class_patching_plain_view():
    """Patching should also work for plain View (non-MethodView)."""
    app = _make_app()

    class Base(flask.views.View):
        methods = ["GET"]

        def dispatch_request(self):
            return "BASE"

    class Override(Base):
        def dispatch_request(self):
            return "OVERRIDE"

    view = Base.as_view("page")
    view.view_class = Override
    app.add_url_rule("/page", view_func=view)

    with app.test_client() as c:
        rv = c.get("/page")
        assert rv.data == b"OVERRIDE"


def test_view_class_patching_preserves_init_args():
    """Patching view_class should still forward constructor arguments
    to the replacement class."""
    app = _make_app()

    class Original(flask.views.View):
        methods = ["GET"]

        def __init__(self, greeting):
            self.greeting = greeting

        def dispatch_request(self):
            return self.greeting

    class Patched(Original):
        def dispatch_request(self):
            return f"patched: {self.greeting}"

    view = Original.as_view("greet", "hello")
    view.view_class = Patched
    app.add_url_rule("/greet", view_func=view)

    with app.test_client() as c:
        rv = c.get("/greet")
        assert rv.data == b"patched: hello"
