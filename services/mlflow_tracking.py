
import logging
from typing import Any

import mlflow

logger = logging.getLogger("smart_grocery.mlflow")


def track_planner_execution(
    *,
    model_name: str,
    status: str,
    duration_seconds: float,
    suggested_quantity: float,
    urgency: str,
) -> None:
    """
    Track Planner Agent execution in MLflow.

    Tracking failures must never interrupt grocery operations.
    """

    try:
        mlflow.set_experiment("Smart-Grocery-Agent")

        active_run = mlflow.active_run()

        with mlflow.start_run(
            run_name="planner-agent",
            nested=active_run is not None,
        ):
            mlflow.set_tag("agent", "planner_agent")
            mlflow.set_tag("execution_status", status)
            mlflow.log_param("model_name", model_name)
            mlflow.log_metric("duration_seconds", duration_seconds)
            mlflow.log_metric("suggested_quantity", suggested_quantity)

            if urgency:
                mlflow.set_tag("urgency", urgency)

        logger.info("Planner execution tracked in MLflow.")

    except Exception:
        logger.exception(
            "MLflow tracking failed. Grocery operations will continue."
        )
