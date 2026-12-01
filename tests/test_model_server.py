import unittest
from unittest.mock import Mock, patch

from atlas.model_server import (
    CPU_IMAGE,
    MODEL_SOURCES,
    NVIDIA_IMAGE,
    RuntimeProfile,
    build_command,
    prepare_models,
    select_profile,
    warmup_models,
)


class ModelServerProfileTests(unittest.TestCase):
    @patch("atlas.model_server.nvidia_available", return_value=True)
    def test_auto_selects_nvidia_when_available(self, _available):
        profile = select_profile("auto")
        self.assertEqual(profile.name, "nvidia")
        self.assertEqual(profile.image, NVIDIA_IMAGE)

    @patch("atlas.model_server.nvidia_available", return_value=False)
    def test_auto_falls_back_to_cpu(self, _available):
        profile = select_profile("auto")
        self.assertEqual(profile.name, "cpu")
        self.assertEqual(profile.image, CPU_IMAGE)

    def test_cpu_command_disables_gpu(self):
        profile = RuntimeProfile("cpu", CPU_IMAGE, 0)
        command = build_command(profile, "podman", threads=8)
        self.assertIn("--device", command)
        self.assertIn("none", command)
        self.assertIn("--threads", command)
        self.assertIn("label=disable", command)
        self.assertNotIn("--device=nvidia.com/gpu=all", command)

    def test_podman_nvidia_command_uses_cdi(self):
        profile = RuntimeProfile("nvidia", NVIDIA_IMAGE, 99)
        command = build_command(profile, "podman")
        self.assertIn("--device=nvidia.com/gpu=all", command)
        self.assertIn("label=disable", command)
        self.assertIn("--models-preset", command)
        self.assertIn("--models-max", command)

    def test_single_profile_keeps_direct_model_mode(self):
        profile = RuntimeProfile("nvidia", NVIDIA_IMAGE, 99)
        command = build_command(profile, "podman", suite="single")
        self.assertIn("-hf", command)
        self.assertIn("99", command)
        self.assertNotIn("--models-preset", command)

    def test_docker_nvidia_command_uses_gpu_flag(self):
        profile = RuntimeProfile("nvidia", NVIDIA_IMAGE, 99)
        command = build_command(profile, "docker")
        self.assertIn("--gpus=all", command)

    def test_host_port_is_bound_to_loopback(self):
        command = build_command(RuntimeProfile("cpu", CPU_IMAGE, 0), "podman")
        self.assertIn("127.0.0.1:8080:8080", command)
        self.assertIn("type=volume,src=atlas-qwen-cache,dst=/root/.cache", command)

    def test_prepare_downloads_every_source(self):
        response = Mock(status_code=200)
        response.raise_for_status.return_value = None
        ready = Mock()
        ready.raise_for_status.return_value = None
        ready.json.return_value = {
            "data": [{"id": source, "status": {"value": "unloaded"}} for source in MODEL_SOURCES.values()]
        }
        output = []
        with patch("requests.post", return_value=response) as post, patch("requests.get", return_value=ready):
            prepare_models("http://127.0.0.1:8080", poll_interval=0, output=output.append)
        self.assertEqual(post.call_count, len(MODEL_SOURCES))
        self.assertEqual(output[-1], "All model files are ready.")

    def test_warmup_calls_every_alias(self):
        response = Mock()
        response.raise_for_status.return_value = None
        with patch("requests.post", return_value=response) as post:
            warmup_models("http://127.0.0.1:8080", output=lambda _message: None)
        aliases = [call.kwargs["json"]["model"] for call in post.call_args_list]
        self.assertEqual(aliases, list(MODEL_SOURCES))


if __name__ == "__main__":
    unittest.main()
