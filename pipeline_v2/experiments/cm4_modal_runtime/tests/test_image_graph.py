"""Offline regression of Modal 1.5.3's deferred local-mount build-order guard."""
import inspect
from pathlib import Path
import unittest

import modal


def original(value):
    return next((v for k, v in vars(value).items() if k.startswith('_sync_original_')), value)


def verify_graph(image):
    # The SDK normally populates deferred mounts during lazy resolution. Model
    # exactly that bookkeeping, then invoke its real guard. Never invoke a
    # loader, resolver, client, file-upload path or remote build.
    seen = set()
    counts = {'build_edges_checked': 0, 'lazy_mount_layers': 0}
    def visit(node):
        node = original(node)
        if id(node) in seen:
            return
        seen.add(id(node))
        for dependency in node.deps():
            visit(dependency)
        loader = getattr(node, '_load', None)
        if not callable(loader):
            return
        closure = inspect.getclosurevars(loader).nonlocals
        if 'base_image' in closure and 'mount' in closure:
            node._deferred_mounts = tuple(original(closure['base_image'])._deferred_mounts)+(closure['mount'],)
            counts['lazy_mount_layers'] += 1
        if closure.get('_do_assert_no_mount_layers'):
            for base in closure.get('base_images', {}).values():
                original(base)._assert_no_mount_layers()
                counts['build_edges_checked'] += 1
    visit(image)
    return counts


class ImageBuildOrderTests(unittest.TestCase):
    def test_current_cpu_image_passes_actual_sdk_build_order_guard(self):
        from pipeline_v2.deployments.modal_cm4_runtime.app import image
        counts = verify_graph(image)
        self.assertGreater(counts['build_edges_checked'], 0)
        self.assertGreater(counts['lazy_mount_layers'], 0)

    def test_old_env_after_local_mount_fails_actual_sdk_guard(self):
        broken = modal.Image.debian_slim().add_local_dir(Path('pipeline_v2'), '/src').env({'X': '1'})
        with self.assertRaisesRegex(modal.exception.InvalidError, 'An image tried to run a build step'):
            verify_graph(broken)


if __name__ == '__main__':
    unittest.main()
