import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
class Contract(unittest.TestCase):
    def test_manifest(self):
        v=json.loads((ROOT/'.claude-plugin/plugin.json').read_text())
        self.assertEqual(v['name'],'storify')
        self.assertLessEqual(len(v['description']),500)
    def test_command_and_skill(self):
        command=(ROOT/'commands/storify.md').read_text()
        self.assertIn('description:',command)
        self.assertIn('skills/storify/SKILL.md',command)
        skill=(ROOT/'skills/storify/SKILL.md').read_text()
        for required in ['Someone','Tension','Obstacle','Risk','Intervention','Future You','DRAFT','HOLD','no 4D','no publication','evidence','explicitly hypothetical']:
            self.assertIn(required,skill)
    def test_sources(self):
        s=(ROOT/'references/sources.md').read_text()
        for reel in ['1024699004041900','1932945614533620','1170810395326520','2902571926778657','1667748865092734','1187403814225188','1815176153952072','1027258466569777']:
            self.assertIn('https://www.facebook.com/reel/'+reel,s)
        self.assertIn('caption',s.lower())
        self.assertIn('user-supplied',s.lower())
        self.assertIn('Kenn Adams',s)
    def test_ninth_reel_and_reframe(self):
        source=(ROOT/'references/sources.md').read_text()
        self.assertIn('https://www.facebook.com/reel/2381085959385100',source)
        self.assertIn('headline and caption',source)
        self.assertIn('full spoken transcript not verified',source)
        skill=(ROOT/'skills/storify/SKILL.md').read_text()
        self.assertIn('Reframe before redesign',skill)
        self.assertIn('same product',skill)
        self.assertIn('do not conceal',skill)
        self.assertIn('Reframe before redesign',(ROOT/'tests/acceptance-scenarios.md').read_text())
        self.assertEqual(json.loads((ROOT/'.claude-plugin/plugin.json').read_text())['version'],'0.2.0')
    def test_tenth_reel_movement(self):
        source=(ROOT/'references/sources.md').read_text()
        self.assertIn('https://www.facebook.com/reel/1921762622601830',source)
        self.assertIn('tenth reel',source.lower())
        canvas=(ROOT/'references/story-canvas.md').read_text()
        for field in ['Fight:', 'Believe:', 'Join:']:
            self.assertIn(field,canvas)
    def test_wider_archive_sources(self):
        import re
        audit=ROOT/'references/public-teaching-audit.md'
        self.assertTrue(audit.is_file())
        text=audit.read_text()
        ids=re.findall(r'https://www.facebook.com/reel/(\d+)',text)
        self.assertEqual(len(set(ids)),55)
        for required in ['caption-level','Instagram','sign-in','playbook','not exhaustive','7483892887911575553','why-darts-is-so-interesting','7468628086494830593','7438111970765164544']:
            self.assertIn(required,text)
    def test_operational_technique_pack(self):
        path=ROOT/'references/techniques.md'
        self.assertTrue(path.is_file())
        skill=(ROOT/'skills/storify/SKILL.md').read_text()
        text=path.read_text()
        self.assertIn('../../references/techniques.md',skill)
        self.assertIn('Quick (default)',skill)
        for required in ['Three-step journey','Outcome-first','Metaphor','Seven plot options','North Star','Sound-off','Buyer-language','Read-aloud','Outcome measurement']:
            self.assertIn(required,text)
        self.assertIn('not a verified result',text)
        self.assertIn('no purchase',text.lower())
    def test_new_behavioral_fixtures(self):
        s=(ROOT/'tests/acceptance-scenarios.md').read_text()
        for required in ['Outcome-first','Metaphor boundary','Sound-off','Buyer-language','Tagline','North Star consistency','Outcome measurement','Alternative six-beat']:
            self.assertIn(required,s)
    def test_no_external_runtime_dependencies(self):
        manifest=json.loads((ROOT/'.claude-plugin/plugin.json').read_text())
        self.assertNotIn('mcpServers',manifest)
        self.assertNotIn('dependencies',manifest)
        self.assertFalse((ROOT/'hooks').exists())
    def test_scenarios_and_canvas(self):
        s=(ROOT/'tests/acceptance-scenarios.md').read_text()
        for scenario in ['Missing proof','Technical answer','Investor','Origin','Rewrite','Release','Hypothetical','Quick']:
            self.assertIn(scenario,s)
        self.assertTrue((ROOT/'references/story-canvas.md').is_file())
if __name__=='__main__':
    unittest.main()
