import unittest, copy, tempfile
from pathlib import Path
import numpy as np
import torch
from grid_controller.lv12_learning import (
    Actor,
    Critic,
    OBS_DIM,
    STATE_DIM,
    gae,
    clipped_loss,
    contract,
    load_policy,
    DayEpisode,
    ROOT,
)
from grid_controller.lv12_profiles import read_profiles
import json


class LearningTests(unittest.TestCase):
    def test_gae_terminal_boundaries(self):
        advantage, returns = gae(
            [1, 2, 3], [0.5, 0.7, 0.1], [False, True, True], gamma=0.9, lam=0.8
        )
        expected_last = 3 - 0.1
        expected_second = 2 - 0.7
        expected_first = 1 + 0.9 * 0.7 - 0.5 + 0.9 * 0.8 * expected_second
        np.testing.assert_allclose(
            advantage, [expected_first, expected_second, expected_last], rtol=1e-6
        )
        np.testing.assert_allclose(returns, advantage + [0.5, 0.7, 0.1])

    def test_actor_is_local_and_ratio_matches_sampling(self):
        actor = Actor()
        obs = torch.zeros(12, OBS_DIM)
        obs[:, 1] = 0.5
        original = actor.act(obs).detach()
        changed = obs.clone()
        changed[0, :] = 10
        torch.testing.assert_close(actor.act(changed)[1:], original[1:])
        actions, z, old = actor.sample(obs)
        new, entropy = actor.statistics(obs, z)
        loss, ratio = clipped_loss(new[None], old[None], torch.ones(1))
        torch.testing.assert_close(ratio, torch.ones_like(ratio))
        self.assertAlmostEqual(loss.item(), -1)
        self.assertTrue(
            torch.all(
                (actions[:, 0] >= 0) & (actions[:, 0] <= 1) & (abs(actions[:, 1]) <= 1)
            )
        )
        self.assertTrue(torch.isfinite(entropy).all())
        self.assertEqual(Critic()(torch.zeros(2, STATE_DIM)).shape, (2,))

    def test_checkpoint_contract_and_roundtrip(self):
        profile = ROOT / "configs/lv12_learning_profiles_v1.json"
        study = ROOT / "configs/lv12_learning_study_v1.json"
        expected = contract(profile, study)
        actor = Actor()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.pt"
            torch.save(dict(actor=actor.state_dict(), contract=expected), path)
            restored, _ = load_policy(path, expected)
            torch.testing.assert_close(
                actor.act(torch.ones(12, OBS_DIM)),
                restored.act(torch.ones(12, OBS_DIM)),
            )
            bad = copy.deepcopy(expected)
            bad["schema"] = 999
            with self.assertRaises(ValueError):
                load_policy(path, bad)

    def test_day_context_and_history(self):
        manifest = read_profiles(ROOT / "configs/lv12_learning_profiles_v1.json")
        settings = json.loads(
            (ROOT / "configs/lv12_learning_study_v1.json").read_text()
        )
        episode = DayEpisode(manifest["days"][0], settings["reward"])
        obs, state = episode.observe()
        self.assertEqual(obs.shape, (12, OBS_DIM))
        self.assertEqual(state.shape, (STATE_DIM,))
        reward, done = episode.step(np.array([[1, 0]] * 12))
        self.assertFalse(done)
        self.assertTrue(np.isfinite(reward))
        obs2, _ = episode.observe()
        np.testing.assert_allclose(obs2[:, 3:5], episode.previous / 8.4, atol=1e-7)
        episode.finish_failed("test interruption")
        report = episode.report()
        self.assertEqual(len(report["rows"]), 48)
        self.assertEqual(report["summary"]["failed_hours"], 23.5)

    def test_study_split_design(self):
        data = read_profiles(ROOT / "configs/lv12_learning_profiles_v1.json")
        self.assertEqual(
            [
                len(data["splits"][s])
                for s in ("training", "validation", "reserved_final")
            ],
            [12, 4, 8],
        )
        for split in data["splits"]:
            families = {
                d["family"] for d in data["days"] if d["id"] in data["splits"][split]
            }
            self.assertEqual(
                families, {"sunny", "cloudy", "high_demand", "uneven_households"}
            )

    def test_ppo_clips_only_when_advantage_would_benefit(self):
        # Positive advantages cap excessive increases; negative advantages cap decreases.
        ratios = torch.tensor([[1.5, 0.5], [1.5, 0.5]])
        loss, _ = clipped_loss(
            ratios.log(), torch.zeros_like(ratios), torch.tensor([1.0, -1.0]), 0.2
        )
        self.assertAlmostEqual(loss.item(), (-1.2 - 0.5 + 1.5 + 0.8) / 4, places=6)

    def test_nighttime_p_latent_does_not_change_likelihood(self):
        actor = Actor()
        obs = torch.zeros(12, OBS_DIM)
        latent = torch.zeros(12, 2)
        changed = latent.clone()
        changed[:, 0] = 100
        first, _ = actor.statistics(obs, latent)
        second, _ = actor.statistics(obs, changed)
        torch.testing.assert_close(first, second)
