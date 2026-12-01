import importlib.util
import os
import unittest
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fetch_daily = load('fetch_daily', 'radar/fetch_daily.py')
send_weekly = load('send_weekly', 'radar/send_weekly.py')


class FetchTest(unittest.TestCase):
    def test_categories_present(self):
        self.assertEqual(set(fetch_daily.CATS), {'ai', 'roleplay', 'creative', 'selfhosted', 'security'})

    def test_env_overrides_exist(self):
        self.assertTrue(fetch_daily.CONFIG.startswith('/'))
        self.assertTrue(fetch_daily.POOL.startswith('/'))


class WeeklyTest(unittest.TestCase):
    def _item(self, name, stars, days):
        created = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        return {'full_name': name, 'stars': stars, 'created_at': created}

    def test_velocity_prefers_fast_growth(self):
        fast = self._item('a/fast', 300, 1)
        slow = self._item('b/slow', 300, 30)
        self.assertGreater(send_weekly.velocity(fast), send_weekly.velocity(slow))

    def test_pick_dedupes_and_limits(self):
        items = [self._item('a/x', 100, 1), self._item('a/x', 100, 1), self._item('b/y', 50, 2)]
        picked = send_weekly.pick(items, n=2)
        self.assertEqual(len(picked), 2)
        self.assertEqual(len({p['full_name'] for p in picked}), 2)


class ConfigApiTest(unittest.TestCase):
    def test_save_and_load(self):
        import tempfile
        api = load('config_api', 'server/config_api.py')
        d = tempfile.mkdtemp()
        old = api.CONFIG_PATH
        api.CONFIG_PATH = os.path.join(d, 'radar_config.json')
        try:
            cfg = api.save_config({'categories': ['ai', 'bogus', 'creative'],
                                   'keywords': [' rust ', 'rust', '', 'x' * 60]})
            self.assertEqual(cfg['categories'], ['ai', 'creative'])
            self.assertEqual(cfg['keywords'][0], 'rust')
            self.assertLessEqual(len(cfg['keywords'][1]), 40)
            loaded = api.load_config()
            self.assertEqual(loaded['categories'], ['ai', 'creative'])
        finally:
            api.CONFIG_PATH = old


if __name__ == '__main__':
    unittest.main()
