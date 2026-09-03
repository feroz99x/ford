from kubernetes.client import models as k8s

k8s_exec_config_resource_requirements_generic_task = {
    "pod_override": k8s.V1Pod(
        spec=k8s.V1PodSpec(
            containers=[
                k8s.V1Container(
                    name="base",
                    resources=k8s.V1ResourceRequirements(
                        requests={"cpu": "500m", "memory": "750Mi"},
                        limits={"cpu": "500m", "memory": "750Mi"}
                    )
                )
            ]
        )
    )
}

k8s_exec_config_resource_requirements_download_upload_extract = {
    "pod_override": k8s.V1Pod(
        spec=k8s.V1PodSpec(
            containers=[
                k8s.V1Container(
                    name="base",
                    resources=k8s.V1ResourceRequirements(
                        requests={"cpu": "1000m", "memory": "1Gi", "ephemeral-storage": "1Gi"},
                        limits={"cpu": "1000m", "memory": "1Gi", "ephemeral-storage": "1Gi"}
                    )
                )
            ]
        )
    )
}