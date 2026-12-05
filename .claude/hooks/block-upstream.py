#!/usr/bin/env python3
"""PreToolUse(Bash) hook: upstream(원본 저장소)으로 쓰는 명령을 막는다.

이 저장소는 fork다. origin = 우리 저장소, upstream = 원본 저장소.
upstream은 받아오기(fetch/pull)로만 쓰고, 아래 명령은 막는다.

- git push: 대상 remote가 upstream이거나 upstream URL일 때.
  remote를 생략하면 현재 브랜치의 push 대상 remote를 확인한다.
- gh pr/issue/release/label/repo 등의 쓰기 명령: 대상 저장소가 upstream일 때.
  --repo를 생략하면 `gh repo set-default`로 정한 저장소를 본다.
  기본 저장소가 정해지지 않았으면 fork에서는 gh가 upstream을 고를 수 있으므로 막는다.
- gh api: upstream 경로(repos/<owner>/<repo>)에 대한 GET 이외의 요청.

막을 때는 exit code 2로 끝내고, 이유를 stderr로 남긴다(Claude에게 전달됨).
"""
import json
import re
import shlex
import subprocess
import sys

UPSTREAM_REMOTE = "upstream"


def git(*args):
    try:
        out = subprocess.run(["git", *args], capture_output=True, text=True, timeout=5)
    except Exception:
        return ""
    return out.stdout.strip() if out.returncode == 0 else ""


def slug_from_url(url):
    # git@github.com:owner/repo.git, https://github.com/owner/repo(.git)
    m = re.search(r"github\.com[:/]+([^/\s]+)/([^/\s]+?)(?:\.git)?/?$", url or "")
    return f"{m.group(1)}/{m.group(2)}".lower() if m else ""


UPSTREAM_SLUG = slug_from_url(git("remote", "get-url", UPSTREAM_REMOTE))
ORIGIN_SLUG = slug_from_url(git("remote", "get-url", "origin"))


def block(reason):
    sys.stderr.write(
        f"[block-upstream] 차단: {reason}\n"
        f"이 저장소는 fork다. 푸시·PR·머지·이슈는 origin({ORIGIN_SLUG or 'origin'})에서만 한다. "
        f"gh 명령에는 --repo {ORIGIN_SLUG or '<origin 저장소>'} 를 붙인다. 우회하지 말고 대상을 바꾼다.\n"
    )
    sys.exit(2)


def is_upstream_target(value):
    if not value or not UPSTREAM_SLUG:
        return False
    v = value.lower().strip()
    if v == UPSTREAM_REMOTE:
        return True
    v = re.sub(r"^https?://github\.com/", "", v)
    v = re.sub(r"\.git$", "", v).strip("/")
    return v == UPSTREAM_SLUG or slug_from_url(value) == UPSTREAM_SLUG


HEREDOC_RE = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1[^\n]*\n.*?\n\s*\2[ \t]*(?=\n|$)", re.S)


def strip_heredocs(command):
    # heredoc 본문(PR 본문, 파일 내용 등)은 실행되는 명령이 아니므로 지운다. 시작 줄의 나머지 명령은 남긴다.
    def keep_first_line(m):
        first = m.group(0).split("\n", 1)[0]
        return first
    return HEREDOC_RE.sub(keep_first_line, command)


def split_segments(command):
    """명령 줄을 &&, ||, ;, |, 줄바꿈, 괄호 기준으로 나눈 토큰 목록들을 돌려준다.
    따옴표 안 문자열(--body "...")은 한 토큰으로 남아 명령으로 읽히지 않는다."""
    command = strip_heredocs(command)
    try:
        lex = shlex.shlex(command, posix=True, punctuation_chars=";&|()\n")
        lex.whitespace = " \t\r"
        lex.whitespace_split = True
        lex.commenters = ""
        tokens = list(lex)
    except ValueError:
        # 따옴표가 안 닫힌 경우: 보수적으로 단순 분리
        return [s.split() for s in re.split(r"&&|\|\||;|\||\n|\(|\)", command) if s.strip()]
    segments, cur = [], []
    for t in tokens:
        if t and set(t) <= set(";&|()\n"):
            if cur:
                segments.append(cur)
            cur = []
        else:
            cur.append(t)
    if cur:
        segments.append(cur)
    return segments


def tokenize(toks):
    # 앞쪽 환경변수 대입, command/exec/sudo 같은 접두어 제거
    while toks and (re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", toks[0]) or toks[0] in ("command", "exec", "sudo", "env", "time")):
        toks = toks[1:]
    return toks


# ---------- git push ----------

GIT_GLOBAL_WITH_ARG = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}


def check_git(toks):
    i = 1
    while i < len(toks) and toks[i].startswith("-"):
        i += 2 if toks[i] in GIT_GLOBAL_WITH_ARG else 1
    if i >= len(toks) or toks[i] != "push":
        return
    args = toks[i + 1:]
    positional = []
    j = 0
    push_opts_with_arg = {"-o", "--push-option", "--receive-pack", "--exec", "--repo"}
    while j < len(args):
        a = args[j]
        if a.startswith("--repo="):
            positional.insert(0, a.split("=", 1)[1])
        elif a in push_opts_with_arg:
            if a == "--repo" and j + 1 < len(args):
                positional.insert(0, args[j + 1])
            j += 1
        elif not a.startswith("-"):
            positional.append(a)
        j += 1

    if positional:
        if is_upstream_target(positional[0]):
            block(f"upstream으로 git push: `{' '.join(toks)}`")
        return

    # remote 생략: 현재 브랜치의 push 대상 remote를 확인
    branch = git("symbolic-ref", "--short", "-q", "HEAD")
    remote = (
        (branch and git("config", f"branch.{branch}.pushRemote"))
        or git("config", "remote.pushDefault")
        or (branch and git("config", f"branch.{branch}.remote"))
    )
    if remote and is_upstream_target(remote):
        block(f"현재 브랜치 `{branch}`의 push 대상이 upstream이다: `{' '.join(toks)}`")


# ---------- gh ----------

READ_ONLY = {
    "pr": {"list", "view", "diff", "checks", "status", "checkout"},
    "issue": {"list", "view", "status"},
    "release": {"list", "view", "download"},
    "label": {"list"},
    "run": {"list", "view", "watch", "download"},
    "workflow": {"list", "view"},
    "repo": {"view", "clone", "list", "fork", "set-default", "create", "gitignore", "license", "sync"},
    "ruleset": {"list", "view", "check"},
    "cache": {"list"},
    "secret": {"list"},
    "variable": {"list", "get"},
}
# gh repo 하위 명령 중 첫 위치 인자가 대상 저장소인 쓰기 명령
REPO_POSITIONAL_TARGET = {"edit", "delete", "rename", "archive", "unarchive"}


def gh_default_repo():
    """`gh repo set-default`는 .git/config의 remote.<name>.gh-resolved에 저장된다."""
    cfg = git("config", "--get-regexp", r"^remote\..*\.gh-resolved$")
    for line in cfg.splitlines():
        key, _, val = line.partition(" ")
        name = key[len("remote."):-len(".gh-resolved")]
        if val == "base":
            return slug_from_url(git("remote", "get-url", name))
        if "/" in val:
            return val.lower()
    return ""


def explicit_repo(args):
    for k, a in enumerate(args):
        if a in ("-R", "--repo") and k + 1 < len(args):
            return args[k + 1]
        if a.startswith("--repo="):
            return a.split("=", 1)[1]
        if a.startswith("-R") and len(a) > 2:
            return a[2:]
    return ""


def check_gh(toks):
    if len(toks) < 2:
        return
    group = toks[1]
    rest = toks[2:]

    if group == "api":
        check_gh_api(toks)
        return

    if group not in READ_ONLY:
        return
    sub = next((a for a in rest if not a.startswith("-")), "")
    if sub in READ_ONLY[group]:
        # 읽기 명령이어도 sync/fork 등은 대상이 upstream일 때 쓰기가 될 수 있지만,
        # gh repo sync <upstream> 은 upstream을 덮어쓰므로 막는다.
        if group == "repo" and sub == "sync":
            pos = [a for a in rest[rest.index(sub) + 1:] if not a.startswith("-")]
            if pos and is_upstream_target(pos[0]):
                block(f"upstream 저장소를 대상으로 한 gh repo sync: `{' '.join(toks)}`")
        return

    target = explicit_repo(rest)
    if group == "repo" and sub in REPO_POSITIONAL_TARGET:
        pos = [a for a in rest[rest.index(sub) + 1:] if not a.startswith("-")]
        if pos:
            target = pos[0]
    # PR/이슈 URL로 직접 지정한 경우
    for a in rest:
        if "github.com/" in a and UPSTREAM_SLUG and UPSTREAM_SLUG in a.lower():
            block(f"upstream URL을 대상으로 한 gh {group} {sub}: `{' '.join(toks)}`")

    if target:
        if is_upstream_target(target):
            block(f"upstream 저장소를 대상으로 한 gh {group} {sub}: `{' '.join(toks)}`")
        return

    default = gh_default_repo()
    if not default:
        block(
            f"`gh {group} {sub}`에 --repo가 없고 gh 기본 저장소도 정해지지 않았다. "
            f"fork에서는 gh가 upstream을 고를 수 있다. --repo {ORIGIN_SLUG} 를 붙이거나 "
            f"`gh repo set-default {ORIGIN_SLUG}`를 실행한다"
        )
    if default == UPSTREAM_SLUG:
        block(f"gh 기본 저장소가 upstream({UPSTREAM_SLUG})이다: `{' '.join(toks)}`")


def check_gh_api(toks):
    if not UPSTREAM_SLUG:
        return
    args = toks[2:]
    method = "GET"
    has_fields = False
    k = 0
    while k < len(args):
        a = args[k]
        if a in ("-X", "--method") and k + 1 < len(args):
            method = args[k + 1].upper()
            k += 1
        elif a.startswith("--method="):
            method = a.split("=", 1)[1].upper()
        elif a.startswith("-X") and len(a) > 2:
            method = a[2:].upper()
        elif a in ("-f", "-F", "--field", "--raw-field", "--input") or a.startswith(("--field=", "--raw-field=", "--input=")):
            has_fields = True
        k += 1
    if method == "GET" and has_fields and not any(a in ("-X", "--method") or a.startswith(("-X", "--method=")) for a in args):
        method = "POST"  # gh api는 필드가 있으면 기본 POST

    joined = " ".join(args).lower()
    owner = UPSTREAM_SLUG.split("/")[0]
    targets_upstream = f"repos/{UPSTREAM_SLUG}" in joined or (
        "graphql" in args and "mutation" in joined and owner in joined
    )
    if targets_upstream and method != "GET":
        block(f"upstream에 대한 gh api {method} 요청: `{' '.join(toks)}`")
    if "graphql" in args and "mutation" in joined and owner in joined:
        block(f"upstream에 대한 gh api graphql mutation: `{' '.join(toks)}`")


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return
    if data.get("tool_name") != "Bash":
        return
    command = (data.get("tool_input") or {}).get("command") or ""
    if not UPSTREAM_SLUG:
        return
    for seg in split_segments(command):
        toks = tokenize(seg)
        if not toks:
            continue
        if toks[0] == "git":
            check_git(toks)
        elif toks[0] == "gh":
            check_gh(toks)


if __name__ == "__main__":
    main()
