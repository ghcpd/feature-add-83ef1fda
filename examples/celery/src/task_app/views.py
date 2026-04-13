import time

from celery.result import AsyncResult
from flask import Blueprint
from flask import request
from flask.views import MethodView

from . import tasks

bp = Blueprint("tasks", __name__, url_prefix="/tasks")


class TaskView(MethodView):
    """Base view for task endpoints with lifecycle hooks for validation
    and response metadata injection."""

    #: Required form fields for POST requests. Subclasses should set this
    #: to a list of ``(name, type)`` tuples.
    required_fields: list[tuple[str, type]] = []

    def before_request_dispatch(self, **kwargs: object) -> None:
        """Validate that required form fields are present and have correct
        types for POST requests."""
        if request.method == "POST" and self.required_fields:
            missing = []
            for field_name, field_type in self.required_fields:
                value = request.form.get(field_name, type=field_type)
                if value is None:
                    missing.append(field_name)
            if missing:
                from werkzeug.exceptions import BadRequest

                raise BadRequest(
                    f"Missing or invalid required fields: {', '.join(missing)}"
                )

    def after_request_dispatch(self, rv: object) -> object:
        """Inject response metadata including timestamp and request info."""
        if isinstance(rv, dict):
            rv["_meta"] = {
                "timestamp": time.time(),
                "endpoint": request.endpoint,
            }
        return rv


class TaskResultView(TaskView):
    """View for checking the result of a submitted task."""

    def get(self, id: str) -> dict[str, object]:
        result = AsyncResult(id)
        ready = result.ready()
        return {
            "ready": ready,
            "successful": result.successful() if ready else None,
            "value": result.get() if ready else result.result,
        }


class AddTaskView(TaskView):
    """View for submitting an addition task."""

    required_fields = [("a", int), ("b", int)]

    def post(self) -> dict[str, object]:
        a = request.form.get("a", type=int)
        b = request.form.get("b", type=int)
        result = tasks.add.delay(a, b)
        return {"result_id": result.id}


class BlockTaskView(TaskView):
    """View for submitting a blocking task."""

    def post(self) -> dict[str, object]:
        result = tasks.block.delay()
        return {"result_id": result.id}


class ProcessTaskView(TaskView):
    """View for submitting a processing task with progress tracking."""

    required_fields = [("total", int)]

    def post(self) -> dict[str, object]:
        result = tasks.process.delay(total=request.form.get("total", type=int))
        return {"result_id": result.id}


bp.add_url_rule("/result/<id>", view_func=TaskResultView.as_view("result"))
bp.add_url_rule("/add", view_func=AddTaskView.as_view("add"))
bp.add_url_rule("/block", view_func=BlockTaskView.as_view("block"))
bp.add_url_rule("/process", view_func=ProcessTaskView.as_view("process"))
