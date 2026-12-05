# langchain_langgraph_langsmith

## 저장소 구성: fork

- `origin` = `citytexi/langchain_langgraph_langsmith`(우리 저장소). 푸시, PR, 머지, 태그, 이슈는 전부 여기서만 한다.
- `upstream` = 원본 저장소. `git fetch upstream`으로 변경을 받아오는 용도로만 쓴다.
- upstream으로 푸시하거나 PR·이슈·코멘트를 올리지 않는다. `.claude/hooks/block-upstream.py` 훅이 이런 명령을 막는다. 막히면 우회하지 말고 대상을 origin으로 바꾼다.
- `gh` 명령에는 `--repo citytexi/langchain_langgraph_langsmith`를 붙인다. fork에서는 `gh`가 upstream을 기본 대상으로 고를 수 있다.

## 브랜치 정책: git flow

- `main`: 배포된 코드. 릴리스·핫픽스 머지와 `vX.Y.Z` 태그만 들어간다.
- `develop`: 통합 브랜치이자 GitHub 기본 브랜치. 새 PR은 기본으로 여기로 간다.
- 모든 변경은 작업 브랜치에서 PR로 들어간다. 그래야 변경마다 리뷰를 거치고, `main`에는 릴리스 단위로만 코드가 들어간다.
- PR이 머지되면 원격 head 브랜치는 자동 삭제된다(저장소 설정).

브랜치를 만들거나, 커밋·PR·릴리스·핫픽스·태그 작업을 하기 전에 `git-flow` 스킬(`.claude/skills/git-flow/SKILL.md`)을 따른다. PR을 머지하거나 머지 뒤 이슈를 현행화할 때는 `merge-pr` 스킬(`.claude/skills/merge-pr/SKILL.md`)을 따른다.

## 커밋

- Conventional Commits 형식: `feat:`, `fix:`, `docs:`, `chore:`, `refactor:`, `test:`.
- `.env`와 API 키는 커밋하지 않는다. Claude API 키는 셸 환경변수 `CLAUDE_STUDY_API_KEY`로 읽는다.
- 푸시, PR 생성, 머지, 태그 푸시는 다른 사람에게 보이고 되돌리기 어렵다. 사용자가 요청한 범위까지만 한다.
