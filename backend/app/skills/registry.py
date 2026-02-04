import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Protocol


@dataclass(frozen=True)
class SkillInfo:
    id: str
    name: str
    description: str
    icon: str = "🛠️"
    priority: int = 0


@dataclass
class SkillResult:
    content: str = ""
    payload: Optional[Dict[str, Any]] = None
    skip_writer: bool = True
    state_updates: Optional[Dict[str, Any]] = None


class Skill(Protocol):
    info: SkillInfo

    def match(self, state: Dict[str, Any]) -> bool: ...

    async def run(self, state: Dict[str, Any]) -> SkillResult: ...


def _normalize_skill_id(raw: str) -> str:
    raw = (raw or "").strip()
    if not raw:
        return ""
    return raw if raw.startswith("skill:") else f"skill:{raw}"


def _parse_explicit_skill_id(user_query: str) -> str:
    text = (user_query or "").strip()
    if not text:
        return ""

    m = re.match(r"^/skill\s+([A-Za-z0-9:_-]+)\b", text)
    if m:
        return _normalize_skill_id(m.group(1))

    m = re.match(r"^/([A-Za-z0-9_-]+)\b", text)
    if m:
        return _normalize_skill_id(m.group(1))

    return ""


class SkillRegistry:
    def __init__(self) -> None:
        self._skills: List[Skill] = []
        self._by_id: Dict[str, Skill] = {}

    def register(self, skill: Skill) -> None:
        skill_id = skill.info.id
        if not skill_id:
            raise ValueError("skill.info.id 不能为空")
        if skill_id in self._by_id:
            raise ValueError(f"重复的 skill id: {skill_id}")
        self._skills.append(skill)
        self._by_id[skill_id] = skill

    def get(self, skill_id: str) -> Optional[Skill]:
        return self._by_id.get(_normalize_skill_id(skill_id))

    def list(self) -> List[SkillInfo]:
        return [s.info for s in sorted(self._skills, key=lambda x: x.info.priority, reverse=True)]

    def pick(self, state: Dict[str, Any]) -> Optional[Skill]:
        user_query = str(state.get("user_query", "") or "")
        explicit = _parse_explicit_skill_id(user_query)
        if explicit:
            return self._by_id.get(explicit)

        for s in sorted(self._skills, key=lambda x: x.info.priority, reverse=True):
            try:
                if s.match(state):
                    return s
            except Exception:
                continue
        return None

