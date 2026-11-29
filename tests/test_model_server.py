import unittest
from unittest.mock import patch

from atlas.model_server import CPU_IMAGE, NVIDIA_IMAGE, RuntimeProfile, build_command, select_profile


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
        self.assertNotIn("--device=nvidia.com/gpu=all", command)

    def test_podman_nvidia_command_uses_cdi(self):
        profile = RuntimeProfile("nvidia", NVIDIA_IMAGE, 99)
        command = build_command(profile, "podman")
        self.assertIn("--device=nvidia.com/gpu=all", command)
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


if __name__ == "__main__":
    unittest.main()
