import importlib.util
from pathlib import Path
import tempfile
import unittest
spec = importlib.util.spec_from_file_location('build_public', Path(__file__).parents[1] / 'scripts/build_public.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class PublicationBoundary(unittest.TestCase):
    def test_private_files_and_symlinks_stay_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'site'; root.mkdir()
            files = ['index.html', 'css/site.css', 'data/summer-camps-2026.json', '.mcp.json', 'CLAUDE.md', 'data/registrations.csv', 'communications/message.html', 'images/.private.json', 'api/openapi.yaml', 'archive/pages/volunteer.html', 'archive/generate_site.py']
            for name in files:
                p = root / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_text('synthetic')
            (root / 'images/leak.json').symlink_to(root / '.mcp.json')
            output = Path(tmp) / 'published'
            self.assertEqual(module.build(root, output), 5)
            self.assertEqual({str(p.relative_to(output)) for p in output.rglob('*') if p.is_file()}, {'index.html', 'css/site.css', 'data/summer-camps-2026.json', 'api/openapi.yaml', 'archive/pages/volunteer.html', '.nojekyll'})
            with self.assertRaises(FileExistsError): module.build(root, output)

if __name__ == '__main__': unittest.main()
