from app.tools.infrastructure_tool import InfrastructureTool
from app.tools.prometheus_tool import PrometheusTool


class VerificationAgent:
    """Verifies service recovery after remediation using health and metric signals."""

    name = "verification_agent"

    def __init__(
        self,
        infra_tool: InfrastructureTool | None = None,
        prometheus_tool: PrometheusTool | None = None,
    ) -> None:
        self.infra_tool = infra_tool or InfrastructureTool()
        self.prometheus_tool = prometheus_tool or PrometheusTool()

    async def run(self, services: list[str], environment: str = "development") -> dict:
        checks: dict[str, dict] = {}
        all_healthy = True
        for svc in services:
            infra_res = await self.infra_tool.execute(service=svc, environment=environment)
            prom_res = await self.prometheus_tool.detect_anomalies(svc)
            infra_ok = infra_res.success and str(
                (infra_res.data or {}).get("status", "")
            ).lower() in {"up", "running", "healthy"}
            err_series = prom_res.get("error_rate_5xx", {}).get("data", {}).get("series", [])
            err_ratio = float(err_series[0]["value"][1]) if err_series else 0.0
            metrics_ok = err_ratio < 0.05
            svc_ok = infra_ok and metrics_ok
            if not svc_ok:
                all_healthy = False
            checks[svc] = {
                "infra_ok": infra_ok,
                "error_rate_5xx": err_ratio,
                "healthy": svc_ok,
            }

        return {
            "recovered": all_healthy and len(services) > 0,
            "services": checks,
        }
