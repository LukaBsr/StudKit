import unittest

from studkit import __main__, geometry, pipeline, registry, server


class PipelineModules(unittest.TestCase):
    def test_command_module_keeps_its_exports(self):
        for name, source in (
            ("build", pipeline),
            ("load_recipe", pipeline),
            ("COLORS", registry),
            ("GLOW", registry),
            ("block", registry),
            ("Build", geometry),
        ):
            with self.subTest(name=name):
                self.assertIs(getattr(__main__, name), getattr(source, name))
        self.assertIs(server.build, pipeline.build)

    def test_generators_are_independent_copies(self):
        registry.generators().clear()
        self.assertIn("inn", registry.generators())
        self.assertIsNone(registry.expansion("inn"))
        self.assertIsNone(registry.expansion([]))
        self.assertTrue(registry.expansion("market"))


if __name__ == "__main__":
    unittest.main()
