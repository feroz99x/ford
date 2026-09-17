from kubernetes.client import models as k8s

# Residual forecast loads three full CAP CSVs into memory (often 80MB+ each on disk).
k8s_exec_config_resource_requirements_forecast_task = {
    "pod_override": k8s.V1Pod(
        spec=k8s.V1PodSpec(
            containers=[
                k8s.V1Container(
                    name="base",
                    resources=k8s.V1ResourceRequirements(
                        requests={"cpu": "1000m", "memory": "8Gi"},
                        limits={"cpu": "2000m", "memory": "8Gi"},
                    ),
                )
            ]
        )
    )
}
