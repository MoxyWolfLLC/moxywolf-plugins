"""STO-001 criteria 7 to 10: the story canvas module and its page.

The module runs in Node. The page's own script also runs in Node, against a small stand-in for the
browser's document and for the host that frames it, so the states, the label and the angle button are
checked by what the page does. Styles, tokens and wording are checked by reading the page.

The finer rules of the input check that the plan left to the builder are written here:
- dotted paths inside the optional fields: angles.0.id, gaps.1, audit.excerpt, audit.findings.T;
  a beats, angles, gaps or audit of the wrong type altogether is named by its own name
- order: mode, title, each beat from S to FY (text, note, evidence), angles (id, title, pitch), gaps,
  draft, status, hold_reason, audit (excerpt, then findings from S to FY), error
- a title or a beat text that is empty or only white space counts as missing
- the page shows angles in the canvas, draft and hold states, never in audit
- the page is in the error state when the result's isError is true or its structuredContent holds
  error at all; an error that is empty or only white space shows the first text item of content
- a tool-input message after a result puts the page back in building until the next result
"""
import copy
import json
import re
import subprocess
import unittest
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / 'app'
REPO = Path(__file__).resolve().parents[3]
MODULE = (APP / 'canvas.mjs').read_text(encoding='utf-8')
PAGE = (APP / 'canvas.html').read_text(encoding='utf-8')
DASHBOARD = (REPO / 'plugins/seo-research/server/dashboard.html').read_text(encoding='utf-8')
STYLE = re.search(r'<style>(.*?)</style>', PAGE, re.S).group(1)

TOOL = 'open_story_canvas'
URI = 'ui://storify/canvas.html'
BEATS = ['S', 'T', 'O', 'R', 'I', 'FY']
EVIDENCE = ['current', 'pilot', 'planned', 'hypothetical', 'none']
ANGLES = [
    {'id': 'a1', 'title': 'The reviewer who caught it', 'pitch': 'Lead with the caveat a reviewer kept.'},
    {'id': 'a2', 'title': 'The cost of a missed source', 'pitch': 'Lead with what a wrong claim costs.'},
]

READ_INPUT = 'let input = ""; for await (const chunk of process.stdin) input += chunk; input = JSON.parse(input);\n'

CALLS = 'import { call } from "./canvas.mjs";\n' + READ_INPUT + '''
process.stdout.write(JSON.stringify(input.map(([name, args]) => call(name, args))));
'''

EXPORTS = 'import { tools, resources } from "./canvas.mjs";\nprocess.stdout.write(JSON.stringify({ tools, resources }));'

# The environment and the network fail on any use by the module. Node's own loader reads the environment
# while it imports, so a use counts when canvas.mjs is on the stack.
SEALED = '''
const fail = (what) => () => { if (new Error().stack.includes("canvas.mjs")) throw new Error("the canvas module used " + what); };
process.env = new Proxy({}, { get: fail("an environment variable"), has: fail("an environment variable"), ownKeys: fail("the environment") });
for (const name of ["fetch", "XMLHttpRequest", "WebSocket", "EventSource"]) globalThis[name] = fail(name);
const stdin = process.stdin;
const { call } = await import("./canvas.mjs");
let input = ""; for await (const chunk of stdin) input += chunk;
process.stdout.write(JSON.stringify(call("open_story_canvas", JSON.parse(input))));
'''

# Runs the page's script with a stand-in document, and a stand-in host when `inHost` is true.
# `body` is the test's own steps; it returns what the test reads.
HARNESS = 'import { readFileSync } from "node:fs";\nimport { call } from "./canvas.mjs";\n' + READ_INPUT + '''
class El {
  constructor(tag) { this.tag = tag; this.attrs = {}; this.kids = []; this.dataset = {}; this.listeners = {}; this.hidden = false; this.parent = null; }
  setAttribute(k, v) { this.attrs[k] = String(v); if (k.startsWith("data-")) this.dataset[k.slice(5)] = String(v); }
  append(...kids) { for (const k of kids) { if (k instanceof El) k.parent = this; this.kids.push(k); } }
  replaceChildren(...kids) { this.kids = []; this.append(...kids); }
  addEventListener(type, fn) { this.listeners[type] = fn; }
  closest() { let n = this; while (n && !(n.tag === "button" && "data-angle" in n.attrs)) n = n.parent; return n; }
  focus() { focused = this; }
  get textContent() { return this.kids.map((k) => (k instanceof El ? k.textContent : String(k))).join(" "); }
  set textContent(v) { this.kids = [String(v)]; }
  all(tag, out = []) { for (const k of this.kids) if (k instanceof El) { if (k.tag === tag) out.push(k); k.all(tag, out); } return out; }
}
let focused = null, onMessage = null;
const sent = [];
const ids = { title: new El("h1"), mode: new El("span"), view: new El("div") };
ids.mode.hidden = true; // the page's markup carries the hidden attribute
const document = {
  body: new El("body"), documentElement: { scrollWidth: 0, scrollHeight: 0 },
  createElement: (tag) => new El(tag), getElementById: (id) => ids[id],
  querySelector: (sel) => ids.view.all("button").find((b) => sel.includes(`"${b.attrs["data-angle"]}"`)) || null,
};
const window = { addEventListener: (type, fn) => { if (type === "message") onMessage = fn; } };
window.parent = input.inHost ? { postMessage: (msg) => sent.push(msg) } : window;
const script = readFileSync("./canvas.html", "utf8").match(/<script>([\\s\\S]*?)<\\/script>/)[1];
new Function("window", "document", "setTimeout", script)(window, document, () => 0);

const tick = () => new Promise((done) => setImmediate(done));
const deliver = (msg, source = window.parent) => onMessage({ source, data: { jsonrpc: "2.0", ...msg } });
const toolInput = (args) => deliver({ method: "ui/notifications/tool-input", params: { arguments: args } });
const toolResult = (result) => deliver({ method: "ui/notifications/tool-result", params: result });
const open = (args) => toolResult(call("open_story_canvas", args));
const answer = async (extra) => { deliver({ id: sent.at(-1).id, ...extra }); await tick(); };
const click = async (i) => { ids.view.listeners.click({ target: ids.view.all("button")[i] }); await tick(); };
const snap = () => ({
  state: document.body.dataset.state, title: ids.title.textContent, label: ids.mode.hidden ? "" : ids.mode.textContent,
  text: ids.view.textContent, pills: ids.view.all("span").map((s) => [s.attrs.class, s.textContent]),
  buttons: ids.view.all("button").map((b) => ({ text: b.textContent, angle: b.attrs["data-angle"], pressed: b.attrs["aria-pressed"], disabled: "disabled" in b.attrs })),
  focused: focused ? focused.attrs["data-angle"] : null,
});
const AsyncFunction = (async () => {}).constructor;
const steps = new AsyncFunction("sent", "tick", "deliver", "toolInput", "toolResult", "open", "answer", "click", "snap", "args", input.body);
process.stdout.write(JSON.stringify(await steps(sent, tick, deliver, toolInput, toolResult, open, answer, click, snap, input.args)));
'''


def node(script, payload=None):
    done = subprocess.run(['node', '--input-type=module', '-e', script], cwd=APP, input=json.dumps(payload),
                          capture_output=True, text=True, encoding='utf-8', timeout=60)
    if done.returncode != 0:
        raise AssertionError(f'node exited {done.returncode}\n{done.stderr}')
    return json.loads(done.stdout)


def call(args, name=TOOL):
    return node(CALLS, [[name, args]])[0]


def page(body, args=None, in_host=True):
    return node(HARNESS, {'body': body, 'args': args, 'inHost': in_host})


def canvas(**fields):
    beats = {key: {'text': f'The {key} beat.', 'evidence': label}
             for key, label in zip(BEATS, EVIDENCE + ['current'])}
    return {'mode': 'workshop', 'title': 'An evidence-honest story', 'beats': beats, **fields}


def audit_canvas(**fields):
    findings = {key: f'The {key} finding.' for key in BEATS}
    return canvas(mode='audit', audit={'excerpt': 'The paragraph as the writer wrote it.', 'findings': findings}, **fields)


def put(args, path, value):
    *parents, last = path.split('.')
    for part in parents:
        args = args[int(part)] if isinstance(args, list) else args[part]
    if isinstance(args, list):
        args[int(last)] = value
    else:
        args[last] = value


def drop(args, path):
    *parents, last = path.split('.')
    for part in parents:
        args = args[int(part)] if isinstance(args, list) else args[part]
    del args[last]
    return args


def rule(selector):
    """The declarations of the one style rule with exactly this selector."""
    found = re.findall(r'(?<![\w-])' + re.escape(selector) + r'\s*\{([^}]*)\}', STYLE)
    assert len(found) == 1, f'{selector}: {len(found)} rules'
    return dict((prop.strip(), value.strip()) for prop, value in
                (decl.split(':', 1) for decl in found[0].split(';') if ':' in decl))


def tokens(css):
    """Every CSS custom property a sheet declares, name to value."""
    return {name: value.strip().upper() for name, value in re.findall(r'(--[\w-]+)\s*:\s*([^;}]+)', css)}


class CanvasModule(unittest.TestCase):
    def refused(self, args, path, name=TOOL):
        result = call(args, name)
        self.assertIs(result.get('isError'), True, result)
        self.assertNotIn('structuredContent', result)
        self.assertEqual([item.get('type') for item in result['content']], ['text'], result)
        message = result['content'][0]['text']
        self.assertEqual(len(message.splitlines()), 1, message)
        self.assertTrue(message.startswith(f'{TOOL} refused: {path} '), message)

    def accepted(self, args, expected=None):
        result = call(args)
        self.assertNotIn('isError', result, result)
        self.assertEqual(result.get('structuredContent'), args if expected is None else expected)
        return result

    # --- what the module is ---
    def test_imports_only_the_standard_library(self):
        specifiers = re.findall(r'''(?:from|import)\s*\(?\s*["']([^"']+)["']''', MODULE)
        self.assertEqual(specifiers, ['node:fs'])
        self.assertNotIn('require(', MODULE)

    def test_no_network_no_file_write_no_environment(self):
        self.assertEqual(re.findall(r'import\s*\{([^}]*)\}', MODULE), [' readFileSync '])
        for word in ('process', 'fetch', 'http', 'WebSocket', 'writeFile', 'appendFile', 'createWriteStream', 'child_process', 'globalThis'):
            self.assertNotIn(word, MODULE, word)
        result = node(SEALED, canvas())
        self.assertEqual(result.get('structuredContent'), canvas())

    def test_exports_one_tool_definition(self):
        tools = node(EXPORTS)['tools']
        self.assertEqual([tool['name'] for tool in tools], [TOOL])
        self.assertIsInstance(tools[0]['description'], str)
        self.assertTrue(tools[0]['description'].strip())
        self.assertEqual(tools[0]['inputSchema']['type'], 'object')

    def test_exports_the_page_as_one_resource(self):
        resources = node(EXPORTS)['resources']
        self.assertEqual(len(resources), 1)
        self.assertEqual(resources[0]['uri'], URI)
        self.assertEqual(resources[0]['mimeType'], 'text/html;profile=mcp-app')
        self.assertEqual(resources[0]['text'], PAGE)
        self.assertEqual(len(re.findall(r'readFileSync\(', MODULE)), 1)   # read once, when the module loads

    def test_schema_gives_the_required_shapes(self):
        schema = node(EXPORTS)['tools'][0]['inputSchema']
        props = schema['properties']
        self.assertEqual(schema['required'], ['mode', 'title', 'beats'])
        self.assertEqual(props['mode']['enum'], ['workshop', 'audit'])
        self.assertEqual(props['title']['type'], 'string')
        self.assertEqual(list(props['beats']['properties']), BEATS)
        self.assertEqual(props['beats']['required'], BEATS)
        for key in BEATS:
            beat = props['beats']['properties'][key]
            self.assertEqual(list(beat['properties']), ['text', 'note', 'evidence'])
            self.assertEqual(beat['required'], ['text', 'evidence'])
            self.assertEqual(beat['properties']['text']['type'], 'string')
            self.assertEqual(beat['properties']['note']['type'], 'string')
            self.assertEqual(beat['properties']['evidence']['enum'], EVIDENCE)

    def test_schema_gives_the_optional_shapes(self):
        props = node(EXPORTS)['tools'][0]['inputSchema']['properties']
        self.assertEqual(list(props), ['mode', 'title', 'beats', 'angles', 'gaps', 'draft', 'status', 'hold_reason', 'audit', 'error'])
        for name in ('draft', 'hold_reason', 'error'):
            self.assertEqual(props[name]['type'], 'string', name)
        self.assertEqual(props['status']['enum'], ['draft', 'hold'])
        self.assertEqual(props['angles']['type'], 'array')
        angle = props['angles']['items']
        self.assertEqual(list(angle['properties']), ['id', 'title', 'pitch'])
        self.assertEqual(angle['required'], ['id', 'title', 'pitch'])
        self.assertEqual({p['type'] for p in angle['properties'].values()}, {'string'})
        self.assertEqual(props['gaps']['type'], 'array')
        self.assertEqual(props['gaps']['items'], {'type': 'string'})
        audit = props['audit']
        self.assertEqual(list(audit['properties']), ['excerpt', 'findings'])
        self.assertEqual(audit['properties']['excerpt']['type'], 'string')
        self.assertEqual(list(audit['properties']['findings']['properties']), BEATS)
        self.assertEqual({p['type'] for p in audit['properties']['findings']['properties'].values()}, {'string'})

    # --- a valid call ---
    def test_valid_call_returns_the_canvas_and_names_the_page(self):
        result = self.accepted(canvas())
        self.assertEqual(result['_meta']['ui']['resourceUri'], URI)
        self.assertEqual([item['type'] for item in result['content']], ['text'])

    def test_summary_is_one_line(self):
        result = self.accepted(canvas(title='Two\nlines of title', error='It broke\nhere', angles=ANGLES, gaps=['No baseline.']))
        summary = result['content'][0]['text']
        self.assertTrue(summary.strip())
        self.assertEqual(len(summary.splitlines()), 1, summary)

    def test_every_optional_field_comes_back_as_given(self):
        self.accepted(canvas(angles=ANGLES, gaps=['No baseline.', 'One customer only.'], draft='A draft.',
                             status='hold', hold_reason='The pilot result is not approved.', error=''))
        self.accepted(audit_canvas(gaps=['No source for the saving.'], status='draft'))
        noted = canvas()
        noted['beats']['I']['note'] = 'No measured outcome is claimed.'
        self.accepted(noted)

    def test_unnamed_fields_are_removed_at_every_level(self):
        clean = audit_canvas(angles=copy.deepcopy(ANGLES))
        extra = copy.deepcopy(clean)
        extra['unnamed'] = 1
        extra['audit']['unnamed'] = 1
        extra['audit']['findings']['unnamed'] = 'x'
        for holder in [*extra['beats'].values(), *extra['angles']]:
            holder['unnamed'] = {'deep': True}
        self.accepted(extra, clean)

    def test_no_default_is_added(self):
        result = self.accepted(canvas())
        self.assertEqual(sorted(result['structuredContent']), ['beats', 'mode', 'title'])
        self.assertEqual(sorted(result['structuredContent']['beats']['S']), ['evidence', 'text'])

    # --- refusals ---
    def test_refuses_a_mode_outside_the_two(self):
        for mode in ('quick', 'Quick', 'Workshop', 'rewrite', '', 3, None):
            self.refused(canvas(mode=mode), 'mode')
        self.refused(drop(canvas(), 'mode'), 'mode')
        for not_an_object in (None, [], 'workshop'):
            self.refused(not_an_object, 'mode')

    def test_refuses_a_title_that_is_missing_or_not_text(self):
        self.refused(drop(canvas(), 'title'), 'title')
        for title in (7, None, ['A title'], '', ' \n\t'):
            self.refused(canvas(title=title), 'title')

    def test_refuses_a_missing_or_unknown_evidence_label(self):
        args = canvas()
        del args['beats']['S']['evidence']
        self.refused(args, 'beats.S.evidence')
        for label in ('proven', 'Current', '', 2, None):
            args = canvas()
            args['beats']['FY']['evidence'] = label
            self.refused(args, 'beats.FY.evidence')

    def test_refuses_a_missing_beat(self):
        for key in BEATS:
            args = canvas()
            del args['beats'][key]
            self.refused(args, f'beats.{key}')
        args = canvas()
        args['beats']['T'] = 'A trial explores a shorter review.'
        self.refused(args, 'beats.T')
        self.refused(drop(canvas(), 'beats'), 'beats')
        self.refused(canvas(beats=[]), 'beats')

    def test_refuses_a_beat_with_no_text(self):
        for text in (None, 4, '', '   '):
            args = canvas()
            args['beats']['T']['text'] = text
            self.refused(args, 'beats.T.text')
        args = canvas()
        del args['beats']['O']['text']
        self.refused(args, 'beats.O.text')

    def test_a_title_or_beat_text_that_is_empty_or_only_white_space_counts_as_missing(self):
        for blank in ('', ' ', '\t', ' \n\t ', '\u00a0', '\u2003\u2028'):
            with self.subTest(blank=blank):
                self.refused(canvas(title=blank), 'title')
                for key in BEATS:
                    args = canvas()
                    args['beats'][key]['text'] = blank
                    self.refused(args, f'beats.{key}.text')
        self.accepted(canvas(title=' A title with space around it '))

    def test_refuses_a_status_outside_its_two_values(self):
        for status in ('final', 'DRAFT', '', 1, None):
            self.refused(canvas(status=status), 'status')

    def test_refuses_an_optional_field_of_the_wrong_type(self):
        cases = [
            ('beats.O.note', 3), ('beats.O.note', None),
            ('angles', 'a1'), ('angles', {}), ('angles.0', 'a1'), ('angles.1.id', 5), ('angles.0.pitch', None),
            ('gaps', 'No baseline.'), ('gaps.1', 4),
            ('draft', 5), ('hold_reason', ['x']),
            ('audit', 'unchanged'), ('audit.excerpt', 1), ('audit.findings', []), ('audit.findings.T', 9),
            ('error', 5), ('error', None),
        ]
        for path, value in cases:
            args = audit_canvas(angles=copy.deepcopy(ANGLES), gaps=['a', 'b'])
            if path == 'draft':
                args = canvas()
            if '.' in path:
                put(args, path, value)
            else:
                args[path] = value
            with self.subTest(path=path, value=value):
                self.refused(args, path)
        for path in ('angles.1.id', 'angles.0.title', 'audit.excerpt', 'audit.findings', 'audit.findings.T'):
            args = audit_canvas(angles=copy.deepcopy(ANGLES))
            drop(args, path)
            with self.subTest(missing=path):
                self.refused(args, path)

    def test_refuses_an_audit_call_with_no_audit(self):
        self.refused(canvas(mode='audit'), 'audit')

    def test_refuses_a_draft_in_audit_mode(self):
        self.refused(audit_canvas(draft='A rewrite.'), 'draft')
        self.refused(audit_canvas(draft=''), 'draft')

    def test_the_first_invalid_field_in_order_is_the_one_named(self):
        beat = {'text': ' ', 'note': 1, 'evidence': 'proven'}
        args = {'mode': 'quick', 'title': ' ', 'beats': {key: dict(beat) for key in BEATS},
                'angles': [{'id': 1, 'title': 2, 'pitch': 3}], 'gaps': [1], 'draft': 1, 'status': 'final',
                'hold_reason': 1, 'audit': {'excerpt': 1, 'findings': {key: 1 for key in BEATS}}, 'error': 1}
        order = [('mode', 'workshop'), ('title', 'A story')]
        for key in BEATS:
            order += [(f'beats.{key}.text', 'A beat.'), (f'beats.{key}.note', 'A note.'), (f'beats.{key}.evidence', 'pilot')]
        order += [('angles.0.id', 'a1'), ('angles.0.title', 'An angle'), ('angles.0.pitch', 'A pitch.'), ('gaps.0', 'A gap.'),
                  ('draft', 'A draft.'), ('status', 'hold'), ('hold_reason', 'A reason.'), ('audit.excerpt', 'An excerpt.')]
        order += [(f'audit.findings.{key}', 'A finding.') for key in BEATS] + [('error', 'An error.')]
        for path, good in order:
            self.refused(args, path)
            put(args, path, good)
        self.accepted(args)

    def test_audit_rules_are_named_at_their_own_place_in_the_order(self):
        # draft comes after gaps and before status; audit after hold_reason and before error
        self.refused(audit_canvas(gaps=[1], draft='A rewrite.', status='final'), 'gaps.0')
        self.refused(audit_canvas(draft='A rewrite.', status='final'), 'draft')
        self.refused(canvas(mode='audit', hold_reason=1, error=1), 'hold_reason')
        self.refused(canvas(mode='audit', error=1), 'audit')

    def test_an_unknown_tool_is_refused_and_named(self):
        result = call(canvas(), 'open_dashboard')
        self.assertIs(result.get('isError'), True)
        self.assertNotIn('structuredContent', result)
        self.assertEqual([item['type'] for item in result['content']], ['text'])
        self.assertIn('open_dashboard', result['content'][0]['text'])


class CanvasPage(unittest.TestCase):
    # --- the bridge ---
    def test_speaks_json_rpc_over_post_message_like_the_dashboard(self):
        for words in ('window.parent.postMessage(', 'jsonrpc: "2.0"', 'ui/initialize', 'ui/notifications/initialized',
                      'ui/notifications/tool-input', 'ui/notifications/tool-result'):
            self.assertIn(words, PAGE)
            self.assertIn(words, DASHBOARD)
        sent = page('return sent;')
        self.assertTrue(all(msg['jsonrpc'] == '2.0' for msg in sent), sent)

    def test_initialize_request_comes_first_then_the_initialized_notification(self):
        before, after = page('const before = [...sent]; await answer({ result: {} }); return [before, sent];')
        self.assertEqual([msg['method'] for msg in before], ['ui/initialize'])
        self.assertIn('id', before[0])
        self.assertEqual([msg['method'] for msg in after][:2], ['ui/initialize', 'ui/notifications/initialized'])
        self.assertNotIn('id', after[1])

    def test_reads_the_arguments_and_the_result_from_params(self):
        building, held = page('toolInput(args); const a = snap(); open(args); return [a, snap()];', canvas(title='From the params'))
        self.assertEqual(building['title'], 'From the params')
        self.assertEqual(held['title'], 'From the params')
        self.assertIn('The FY beat.', held['text'])

    def test_reads_every_shape_the_schema_gives(self):
        args = canvas(angles=ANGLES, gaps=['No baseline yet.'], draft='The draft text.', status='hold', hold_reason='Awaiting approval.')
        args['beats']['R']['note'] = 'A caveat on the risk.'
        held = page('open(args); return snap();', args)
        for words in ('The S beat.', 'A caveat on the risk.', 'The reviewer who caught it', 'Lead with what a wrong claim costs.',
                      'No baseline yet.', 'The draft text.', 'Awaiting approval.'):
            self.assertIn(words, held['text'])
        audit = page('open(args); return snap();', audit_canvas())
        self.assertIn('The paragraph as the writer wrote it.', audit['text'])
        self.assertIn('The T finding.', audit['text'])

    # --- one file ---
    def test_one_file_with_no_outside_script_style_or_font(self):
        self.assertEqual(len(re.findall(r'<script\b', PAGE)), 1)
        self.assertEqual(len(re.findall(r'<style\b', PAGE)), 1)
        for outside in ('<link', 'src=', '@import', 'url(', '@font-face', 'http://', 'https://', '//cdn', '<iframe', '<img'):
            self.assertNotIn(outside, PAGE, outside)

    # --- the seven states ---
    def test_empty_when_it_has_received_nothing(self):
        self.assertEqual(page('return snap();')['state'], 'empty')
        self.assertEqual(page('return snap();', in_host=False)['state'], 'empty')
        self.assertIn('<body data-state="empty">', PAGE)

    def test_building_after_a_tool_input_and_before_a_result(self):
        self.assertEqual(page('toolInput(args); return snap();', canvas())['state'], 'building')
        self.assertEqual(page('toolInput(args); open(args); return snap();', canvas())['state'], 'canvas')

    def test_a_tool_input_after_a_result_goes_back_to_building(self):
        states = page('open(args); const a = snap(); toolInput(args); const b = snap(); open(args); return [a, b, snap()];', canvas(draft='A draft.'))
        self.assertEqual([s['state'] for s in states], ['draft', 'building', 'draft'])

    def test_canvas_state(self):
        self.assertEqual(page('open(args); return snap();', canvas(angles=ANGLES, gaps=['A gap.']))['state'], 'canvas')
        self.assertEqual(page('open(args); return snap();', canvas(draft=' \n', status='draft'))['state'], 'canvas')

    def test_draft_state_needs_a_character_that_is_not_white_space(self):
        held = page('open(args); return snap();', canvas(draft='A draft.'))
        self.assertEqual(held['state'], 'draft')
        self.assertIn(['pill st-draft', 'DRAFT'], held['pills'])

    def test_hold_state(self):
        held = page('open(args); return snap();', canvas(status='hold', hold_reason='Awaiting approval.', draft='A draft.'))
        self.assertEqual(held['state'], 'hold')
        self.assertIn(['pill st-hold', 'HOLD'], held['pills'])
        self.assertNotIn(['pill st-draft', 'DRAFT'], held['pills'])

    def test_audit_state(self):
        self.assertEqual(page('open(args); return snap();', audit_canvas(status='hold'))['state'], 'audit')

    def test_error_state_when_is_error_is_true(self):
        held = page('open(args); return snap();', canvas(mode='quick'))
        self.assertEqual(held['state'], 'error')
        self.assertIn(f'{TOOL} refused: mode ', held['text'])

    def test_error_state_when_the_canvas_holds_error(self):
        held = page('open(args); return snap();', canvas(error='The source could not be read.', draft='A draft.'))
        self.assertEqual(held['state'], 'error')
        self.assertIn('The source could not be read.', held['text'])
        self.assertNotIn('A draft.', held['text'])

    def test_an_error_that_is_present_counts_even_when_blank(self):
        for blank in ('', ' ', ' \n\t'):
            with self.subTest(blank=blank):
                args = audit_canvas(error=blank, status='hold')
                held = page('open(args); return snap();', args)
                self.assertEqual(held['state'], 'error')
                self.assertEqual(held['label'], '')
                # the tool's own result: its one line of content is the first text item
                self.assertIn(call(args)['content'][0]['text'], held['text'])
                self.assertNotIn('The T finding.', held['text'])
                body = 'toolResult({ structuredContent: { mode: "workshop", draft: "A draft.", error: args }, content: [{ type: "image" }, { type: "text", text: "First words." }] }); return snap();'
                held = page(body, blank)
                self.assertEqual(held['state'], 'error')
                self.assertIn('First words.', held['text'])
                for content in ('[]', '[{ type: "image" }]', 'undefined'):
                    body = f'toolResult({{ structuredContent: {{ mode: "workshop", error: args }}, content: {content} }}); return snap();'
                    held = page(body, blank)
                    self.assertEqual(held['state'], 'error')
                    self.assertIn('An error came with no message.', held['text'])

    def test_error_shows_the_first_text_item_when_there_is_no_error_text(self):
        body = 'toolResult({ isError: true, content: [{ type: "image" }, { type: "text", text: "First words." }, { type: "text", text: "Second." }] }); return snap();'
        held = page(body)
        self.assertEqual(held['state'], 'error')
        self.assertIn('First words.', held['text'])
        self.assertNotIn('Second.', held['text'])

    def test_the_first_state_that_fits_wins(self):
        body = '''
          const everything = { mode: "audit", status: "hold", draft: "A draft.", error: "Broken." };
          const states = [];
          for (const leave of [[], ["error"], ["error", "mode"], ["error", "mode", "status"], ["error", "mode", "status", "draft"]]) {
            const held = { ...everything }; for (const key of leave) delete held[key];
            toolResult({ structuredContent: held }); states.push(snap().state);
          }
          toolResult({ isError: true, structuredContent: { mode: "audit" }, content: [] }); states.push(snap().state);
          return states;'''
        self.assertEqual(page(body), ['error', 'audit', 'hold', 'draft', 'canvas', 'error'])

    # --- the mode label ---
    def test_shows_the_mode_of_the_result_it_holds(self):
        for args, label in ((canvas(), 'Workshop'), (canvas(draft='A draft.'), 'Workshop'),
                            (canvas(status='hold'), 'Workshop'), (audit_canvas(), 'Audit')):
            self.assertEqual(page('open(args); return snap();', args)['label'], label)

    def test_no_label_in_the_empty_building_and_error_states(self):
        body = 'const a = snap(); toolInput(args); const b = snap(); open({ ...args, error: "Broken." }); return [a, b, snap()];'
        labels = page(body, audit_canvas())
        self.assertEqual([(s['state'], s['label']) for s in labels], [('empty', ''), ('building', ''), ('error', '')])
        self.assertRegex(PAGE, r'<span id="mode"[^>]*\bhidden\b')

    def test_no_other_mode_and_no_control_that_changes_mode(self):
        self.assertNotIn('quick', PAGE.lower())
        for control in ('<a ', '<a>', '<select', '<input', '<textarea', '<button', '<form', '<option', 'contenteditable'):
            self.assertNotIn(control, PAGE.lower(), control)
        made = set(re.findall(r'\bh\("(\w+)"', PAGE))
        self.assertFalse(made & {'a', 'select', 'input', 'textarea', 'form', 'option'}, made)
        held = page('open(args); return snap();', canvas(angles=ANGLES, draft='A draft.', gaps=['A gap.']))
        self.assertEqual([b['angle'] for b in held['buttons']], ['0', '1'])      # the only buttons choose an angle
        self.assertEqual(page('open(args); return snap();', audit_canvas())['buttons'], [])

    # --- audit ---
    def test_audit_shows_the_excerpt_and_says_the_draft_is_unchanged(self):
        held = page('open(args); return snap();', audit_canvas())
        self.assertIn('The paragraph as the writer wrote it.', held['text'])
        self.assertIn('the draft is unchanged', held['text'].lower())

    # --- the two lines ---
    def test_credit_line_names_chris_hewitt(self):
        self.assertIn('chris hewitt', re.search(r'<footer.*?</footer>', PAGE, re.S | re.I).group(0).lower())

    def test_a_line_says_nothing_here_publishes_or_sends(self):
        lines = [line.lower() for line in PAGE.splitlines()]
        self.assertTrue(any('nothing here' in line and 'publishes' in line and 'sends' in line for line in lines))

    # --- angles ---
    def test_each_angle_has_a_button(self):
        for args in (canvas(angles=ANGLES), canvas(angles=ANGLES, draft='A draft.'), canvas(angles=ANGLES, status='hold')):
            held = page('open(args); return snap();', args)
            self.assertEqual(len(held['buttons']), len(ANGLES), held['state'])

    def test_angles_are_never_shown_in_audit(self):
        held = page('open(args); return snap();', audit_canvas(angles=ANGLES))
        self.assertEqual(held['buttons'], [])
        self.assertNotIn('The reviewer who caught it', held['text'])

    def test_pressing_the_button_sends_update_model_context(self):
        sent = page('open(args); await click(1); return sent;', canvas(angles=ANGLES))
        request = sent[-1]
        self.assertEqual(request['jsonrpc'], '2.0')
        self.assertEqual(request['method'], 'ui/update-model-context')
        self.assertIn('id', request)
        content = request['params']['content']
        self.assertEqual([item['type'] for item in content], ['text'])
        self.assertIn(ANGLES[1]['title'], content[0]['text'])
        self.assertIn(ANGLES[1]['id'], content[0]['text'])
        self.assertEqual(request['params']['structuredContent'], {'chosen_angle': ANGLES[1]})

    def test_on_a_result_the_page_marks_the_angle_as_chosen(self):
        before, after = page('open(args); await click(1); const a = snap(); await answer({ result: {} }); return [a, snap()];', canvas(angles=ANGLES))
        self.assertEqual([b['pressed'] for b in before['buttons']], ['false', 'false'])
        self.assertEqual([b['pressed'] for b in after['buttons']], ['false', 'true'])
        self.assertEqual(after['buttons'][1]['text'], 'Chosen')
        self.assertIn(['pill ev-current', 'Chosen'], after['pills'])
        self.assertEqual(after['focused'], '1')

    def test_on_an_error_answer_the_page_shows_the_message_beside_the_button(self):
        body = 'open(args); await click(0); await answer({ error: { code: -32000, message: "The host said no." } }); return snap();'
        held = page(body, canvas(angles=ANGLES))
        self.assertIn('The host said no.', held['text'])
        self.assertIn(['small angle-error', 'The host said no.'], held['pills'])
        self.assertEqual([b['pressed'] for b in held['buttons']], ['false', 'false'])
        alone = page('open(args); await click(0); return [snap(), sent];', canvas(angles=ANGLES), in_host=False)
        self.assertEqual(alone[1], [])                                       # opened from its file, it posts nothing
        self.assertEqual(len([p for p in alone[0]['pills'] if p[0] == 'small angle-error']), 1)

    def test_never_sends_a_chat_message_and_never_calls_a_tool(self):
        self.assertNotIn('ui/message', PAGE)
        self.assertNotIn('tools/call', PAGE)
        body = 'await answer({ result: {} }); toolInput(args); open(args); await click(0); await answer({ result: {} }); return sent;'
        methods = {msg.get('method') for msg in page(body, canvas(angles=ANGLES))}
        self.assertEqual(methods, {'ui/initialize', 'ui/notifications/initialized', 'ui/notifications/size-changed', 'ui/update-model-context'})

    def test_ignores_a_message_that_is_not_from_the_host(self):
        body = 'deliver({ method: "ui/notifications/tool-result", params: { structuredContent: args } }, {}); return snap();'
        self.assertEqual(page(body, canvas())['state'], 'empty')

    # --- color ---
    def test_every_color_token_matches_the_dashboard_and_there_is_no_other(self):
        ours, theirs = tokens(STYLE), tokens(DASHBOARD)
        self.assertTrue(ours)
        for name, value in ours.items():
            self.assertRegex(value, r'^#[0-9A-F]{6}$', name)                 # a token is a color; the page has no other custom property
            self.assertEqual(theirs.get(name), value, name)
        self.assertNotRegex(PAGE.replace(STYLE, ''), r'--[a-z][\w-]*\s*:|setProperty|var\(')   # none set outside the sheet

    def test_the_dashboard_declares_the_ten_tokens_the_labels_use(self):
        ten = {'--teal-tint', '--teal-ink', '--blue-tint', '--blue-ink', '--gold-tint', '--gold-ink',
               '--orange-tint', '--orange-ink', '--sand', '--ink'}
        self.assertLessEqual(ten, set(tokens(DASHBOARD)))
        self.assertLessEqual(ten, set(tokens(STYLE)))

    def test_evidence_labels_and_statuses_use_the_tokens(self):
        pairs = {'.ev-current': 'teal', '.ev-pilot': 'blue', '.ev-planned': 'gold', '.ev-none': 'orange',
                 '.st-draft': 'gold', '.st-hold': 'orange'}
        for selector, color in pairs.items():
            self.assertEqual(rule(selector), {'background': f'var(--{color}-tint)', 'color': f'var(--{color}-ink)'}, selector)
        self.assertEqual(rule('.ev-hypothetical'), {'background': 'var(--sand)', 'color': 'var(--ink)'})
        held = page('open(args); return snap();', canvas())
        drawn = [pill for pill in held['pills'] if pill[0].startswith('pill ev-')]
        self.assertEqual([pill[0] for pill in drawn], [f'pill ev-{label}' for label in EVIDENCE + ['current']])

    def test_ink_colors_text_only(self):
        uses = re.findall(r'([\w-]+)\s*:[^;{}]*var\(--ink\)', STYLE)
        self.assertTrue(uses)
        self.assertEqual(set(uses), {'color'})

    def test_no_black_or_near_black_background(self):
        values = tokens(STYLE)
        backgrounds = re.findall(r'\bbackground(?:-color)?\s*:\s*([^;}]+)', STYLE)
        self.assertTrue(backgrounds)
        for value in backgrounds:
            name = re.fullmatch(r'var\((--[\w-]+)\)', value.strip())
            self.assertIsNotNone(name, f'a background that is not a token: {value}')
            red, green, blue = (int(values[name.group(1)][i:i + 2], 16) for i in (1, 3, 5))
            self.assertFalse(red < 64 and green < 64 and blue < 64, value)
        for inline in ('style=', '.style.', 'bgcolor', 'gradient('):
            self.assertNotIn(inline, PAGE, inline)

    # --- motion ---
    def test_no_rule_says_transition_all(self):
        self.assertNotRegex(PAGE, r'transition\s*:\s*all')
        self.assertNotRegex(PAGE, r'transition-property\s*:\s*all')

    def test_motion_stops_under_prefers_reduced_motion(self):
        reduced = re.search(r'@media \(prefers-reduced-motion: reduce\)\s*\{((?:[^{}]*\{[^{}]*\})*)\s*\}', STYLE)
        self.assertIsNotNone(reduced)
        outside = STYLE.replace(reduced.group(0), '')
        moving = re.findall(r'([^{};]+)\{[^{}]*\b(?:animation|transition)\s*:', outside)
        self.assertTrue(moving)
        for selector in moving:
            stopped = re.search(re.escape(selector.strip()) + r'\s*\{([^}]*)\}', reduced.group(1))
            self.assertIsNotNone(stopped, selector)
            self.assertRegex(stopped.group(1), r'(animation|transition)\s*:\s*none')


if __name__ == '__main__':
    unittest.main()
