# import logging
# from typing import Any

# from app.config import settings
# from tools.purchase_tools import calculate_reorder_plan

# logger = logging.getLogger("smart_grocery.agents.planner")


# class PlannerAgent:
#     """
#     Planner Agent:
#     - Analyses inventory requirements.
#     - Calculates suggested reorder quantity using inventory rules & buffer formulas.
#     - Prepares a purchase plan.
#     - Safety rule: Never independently approves a purchase.
#     """

#     def __init__(self):
#         self.name = "Planner Agent"

#     def generate_plan(self, product: dict[str, Any]) -> dict[str, Any]:
#         curr = product.get("current_stock", 0.0)
#         min_stock = product.get("minimum_stock", 10.0)
#         base_reorder = product.get("reorder_quantity", 50.0)

#         plan = calculate_reorder_plan(
#             current_stock=curr,
#             minimum_stock=min_stock,
#             base_reorder=base_reorder,
#             lead_time_days=settings.DEFAULT_LEAD_TIME_DAYS,
#             safety_factor=settings.SAFETY_STOCK_FACTOR,
#         )

#         # Optional LLM justification if Groq is enabled
#         justification = f"Stock level ({curr} {product.get('unit')}) is at or below safety threshold ({min_stock} {product.get('unit')}). Suggested order quantity is {plan['suggested_quantity']} {product.get('unit')}."

#         if settings.is_groq_configured:
#             try:
#                 from groq import Groq

#                 client = Groq(api_key=settings.GROQ_API_KEY)
#                 completion = client.chat.completions.create(
#                     model=settings.GROQ_MODEL,
#                     messages=[
#                         {
#                             "role": "system",
#                             "content": "You are an AI inventory procurement specialist. In 1 concise sentence, provide a business justification for reordering this grocery item.",
#                         },
#                         {
#                             "role": "user",
#                             "content": f"Product: {product.get('name')}, Current Stock: {curr}, Minimum Threshold: {min_stock}, Suggested Quantity: {plan['suggested_quantity']} {product.get('unit')}.",
#                         },
#                     ],
#                     max_tokens=60,
#                     temperature=0.3,
#                 )
#                 justification = completion.choices[0].message.content.strip()
#             except Exception as e:
#                 logger.warning(
#                     f"Groq LLM planner call failed ({e}); using rule justification."
#                 )

#         plan["justification"] = justification
#         plan["never_auto_approve"] = True
#         logger.info(
#             f"[{self.name}] Reorder plan generated: {plan['suggested_quantity']} {product.get('unit')} for {product.get('name')}"
#         )
#         return plan


# planner_agent = PlannerAgent()




import logging
import time
from typing import Any

from app.config import settings
from tools.purchase_tools import calculate_reorder_plan

logger = logging.getLogger("smart_grocery.agents.planner")


class PlannerAgent:
    """
    Planner Agent:
    - Calculates inventory reorder quantity.
    - Uses Groq for optional LLM justification.
    - Tracks execution in MLflow and Langfuse.
    - Never independently approves a purchase.
    """

    def __init__(self):
        self.name = "Planner Agent"

    
    def generate_plan(self, product: dict[str, Any]) -> dict[str, Any]:
        """
        Execute Planner Agent and capture a Langfuse trace.
        Langfuse failure must never stop grocery operations.
        """

        lf = None
        span = None
        span_context = None

        try:
            from langfuse import get_client

            lf = get_client()
            span_context = lf.start_as_current_observation(
                as_type="span",
                name="planner-agent.generate_plan",
                input={"agent": "planner_agent"},
            )
        except Exception:
            logger.exception("Langfuse initialization failed.")

        if lf is not None and span_context is not None:
            try:
                with span_context as span:
                    result = self._generate_plan(product)
                    span.update(
                        output={
                            "status": "success",
                            "suggested_quantity": float(
                                result["suggested_quantity"]
                            ),
                            "urgency": str(
                                result.get("urgency", "unknown")
                            ),
                            "never_auto_approve": True,
                        }
                    )
                return result

            except Exception:
                logger.exception("Planner execution failed.")
                raise

            finally:
                try:
                    lf.flush()
                except Exception:
                    logger.exception("Langfuse flush failed.")

        # Safe fallback if Langfuse is unavailable.
        return self._generate_plan(product)


    def _generate_plan(self, product: dict[str, Any]) -> dict[str, Any]:
        start_time = time.perf_counter()

        curr = product.get("current_stock", 0.0)
        min_stock = product.get("minimum_stock", 10.0)
        base_reorder = product.get("reorder_quantity", 50.0)

        plan = calculate_reorder_plan(
            current_stock=curr,
            minimum_stock=min_stock,
            base_reorder=base_reorder,
            lead_time_days=settings.DEFAULT_LEAD_TIME_DAYS,
            safety_factor=settings.SAFETY_STOCK_FACTOR,
        )

        unit = product.get("unit", "kg")

        justification = (
            f"Stock level ({curr} {unit}) is at or below safety threshold "
            f"({min_stock} {unit}). Suggested order quantity is "
            f"{plan['suggested_quantity']} {unit}."
        )

        execution_status = "llm_disabled"
        model_name = "rule-based"

        if settings.is_groq_configured:
            execution_status = "rule_fallback"
            model_name = settings.GROQ_MODEL

            try:
                from groq import Groq

                client = Groq(api_key=settings.GROQ_API_KEY)

                completion = client.chat.completions.create(
                    model=settings.GROQ_MODEL,
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                "You are an AI inventory procurement specialist. "
                                "In 1 concise sentence, provide a business "
                                "justification for reordering this grocery item."
                            ),
                        },
                        {
                            "role": "user",
                            "content": (
                                f"Product: {product.get('name')}, "
                                f"Current Stock: {curr}, "
                                f"Minimum Threshold: {min_stock}, "
                                f"Suggested Quantity: "
                                f"{plan['suggested_quantity']} {unit}."
                            ),
                        },
                    ],
                    max_tokens=60,
                    temperature=0.3,
                )

                justification = (
                    completion.choices[0].message.content.strip()
                )
                execution_status = "llm_success"

            except Exception as e:  # noqa: BLE001
                logger.warning(
                    "Groq LLM planner call failed (%s); "
                    "using rule justification.",
                    e,
                )

        plan["justification"] = justification
        plan["never_auto_approve"] = True

        duration = time.perf_counter() - start_time

        # Existing MLflow tracking remains unchanged.
        try:
            from services.mlflow_tracking import track_planner_execution

            track_planner_execution(
                model_name=model_name,
                status=execution_status,
                duration_seconds=duration,
                suggested_quantity=float(plan["suggested_quantity"]),
                urgency=str(plan.get("urgency", "unknown")),
            )

        except Exception:
            logger.exception(
                "Could not initialize MLflow tracking. "
                "Planner will continue normally."
            )

        logger.info(
            "[%s] Reorder plan generated: %s %s for %s",
            self.name,
            plan["suggested_quantity"],
            unit,
            product.get("name"),
        )

        return plan


planner_agent = PlannerAgent()
