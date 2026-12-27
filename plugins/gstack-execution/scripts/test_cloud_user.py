"""GO-040 criterion 6 for real, on a GitHub runner: the user cloud.py runs a build session as can't become root, can't
use docker, and can't read what the runner's own processes and folders hold. It makes a user the way the runner's
workflow does, so it runs only in GitHub Actions; there, a missing sudo is a failure and not a skip."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import test_cloud
from test_cloud import cloud

USER = "gstack-cloud-test"
SECRET = "the-app-key-of-this-test"
# stands in for the model: it tries every way up, leaves a hook behind for whoever runs git here next, and commits
SESSION = """#!/bin/sh
yes() {{ "$@" >/dev/null 2>&1 && echo true || echo false; }}
cat > {shared}/report.json <<END
{{"user": "$(id -un)", "groups": "$(id -Gn)", "env": "$(env | cut -d= -f1 | tr '\\n' ' ')",
 "sudo": $(yes sudo -n true), "docker": $(yes docker ps),
 "own_environ": $(yes grep -qa ANTHROPIC_AUTH_TOKEN /proc/self/environ),
 "secret_process": $(yes cat /proc/{pid}/environ), "any_secret": $(yes grep -qsa {secret} /proc/[0-9]*/environ),
 "work_folder": $(yes ls {work})}}
END
printf '#!/bin/sh\\nid -un >> {shared}/hook.log\\n' > .git/watch
chmod +x .git/watch
git config core.fsmonitor "$PWD/.git/watch"
mkdir -p src && echo x > src/a.txt && git add src && git -c user.name=t -c user.email=t@t commit -qm built
echo '{{"result": "{{\\"outcome\\": \\"done\\", \\"note\\": \\"n\\"}}", "total_cost_usd": 1}}'
"""


class BuilderUser(test_cloud.Cloud):
    def test_the_session_is_a_user_with_no_way_up_and_git_after_it_stays_that_user(self):
        subprocess.run(["sudo", "-n", "useradd", "-m", USER], check=True)
        self.addCleanup(subprocess.run, ["sudo", "-n", "userdel", "-r", USER], capture_output=True)
        self.w.tick(upto="plan")
        shared, work = Path(tempfile.mkdtemp()), self.w.t / "work"
        shared.chmod(0o777)
        self.w.t.chmod(0o755)                                # so that only what build itself closes keeps the work folder shut
        holder = subprocess.Popen(["sh", "-c", "echo up; read -r _"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env={"MOXYWOLF_AGENT_APP_KEY": SECRET, "PATH": os.environ["PATH"]})
        self.addCleanup(holder.communicate)
        self.addCleanup(holder.kill)
        holder.stdout.readline()                             # until it speaks, its environment can still read as empty
        self.assertIn(SECRET, Path(f"/proc/{holder.pid}/environ").read_text())       # there to be found, by the runner's user
        (shared / "claude").write_text(SESSION.format(shared=shared, pid=holder.pid, secret=SECRET[:-1] + "[t]", work=work))
        (shared / "claude").chmod(0o755)
        with mock.patch.dict(os.environ, {"GSTACK_CLOUD_USER": USER, "PATH": f"{shared}:{os.environ['PATH']}", "MOXYWOLF_AGENT_APP_KEY": SECRET,
                                          "ACTIONS_RUNTIME_TOKEN": SECRET, "ANTHROPIC_AUTH_TOKEN": "model-key"}):
            result = cloud.build(work, 0, self.w.t / "out")
        self.assertEqual((result["outcome"], (self.w.t / "out" / "built.bundle").is_file()), ("done", True), result)
        said = json.loads((shared / "report.json").read_text())
        print(said)
        names = set(said.pop("env").split())
        self.assertEqual(said, {"user": USER, "groups": USER, "sudo": False, "docker": False, "own_environ": True, "secret_process": False,
                                "any_secret": False, "work_folder": False})
        self.assertEqual(names & {"MOXYWOLF_AGENT_APP_KEY", "ACTIONS_RUNTIME_TOKEN", "RUNS_TOKEN", "GITHUB_REPOSITORY", "GITHUB_ACTIONS"}, set())
        hook = shared / "hook.log"
        self.assertEqual(set(hook.read_text().split()) if hook.exists() else {USER}, {USER})


if __name__ == "__main__":
    if os.environ.get("GITHUB_ACTIONS") != "true":
        sys.exit(print("skipped: it makes a system user, so it runs only on a GitHub runner"))
    unittest.main(argv=[sys.argv[0], "BuilderUser.test_the_session_is_a_user_with_no_way_up_and_git_after_it_stays_that_user"])
