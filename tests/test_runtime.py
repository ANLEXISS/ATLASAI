import unittest

from atlas.runtime import VoiceActivityTracker


class VoiceActivityTrackerTests(unittest.TestCase):
    def test_stops_after_speech_and_trailing_silence(self):
        tracker = VoiceActivityTracker(threshold=100, silence_frames=2, minimum_frames=3)
        self.assertFalse(tracker.update(0))
        self.assertFalse(tracker.update(200))
        self.assertFalse(tracker.update(0))
        self.assertTrue(tracker.update(0))

    def test_does_not_stop_before_speech(self):
        tracker = VoiceActivityTracker(threshold=100, silence_frames=2, minimum_frames=1)
        self.assertFalse(tracker.update(0))
        self.assertFalse(tracker.update(0))


if __name__ == "__main__":
    unittest.main()
