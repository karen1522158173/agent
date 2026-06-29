# -*- coding: utf-8 -*-
"""三国狼人杀游戏工具函数。"""

from __future__ import annotations

import inspect
import random
from collections import Counter
from typing import Any, Dict, List, Optional, Sequence, Tuple

try:
    from agentscope.agent import AgentBase
    from agentscope.message import Msg
except ImportError:
    class AgentBase:
        """AgentScope 未安装时的轻量占位类，便于工具函数单测。"""

        def __init__(self, name: str = "Agent") -> None:
            self.name = name

    class Msg:
        """AgentScope Msg 的轻量占位类。"""

        def __init__(self, name: str, content: str, role: str) -> None:
            self.name = name
            self.content = content
            self.role = role


MAX_GAME_ROUND = 10
MAX_DISCUSSION_ROUND = 3
NO_VOTE = "弃票"

CHINESE_NAMES = [
    "刘备", "关羽", "张飞", "诸葛亮", "赵云",
    "曹操", "司马懿", "典韦", "许褚", "夏侯惇",
    "孙权", "周瑜", "陆逊", "甘宁", "太史慈",
    "吕布", "貂蝉", "董卓", "袁绍", "袁术",
]


def get_player_name(player: Any) -> str:
    """从 Agent 对象、字典或字符串中提取玩家名。"""
    if isinstance(player, str):
        return player
    if isinstance(player, dict):
        return str(player.get("name", "未知玩家"))
    return str(getattr(player, "name", "未知玩家"))


def get_player_role(player: Any, roles: Optional[Dict[str, str]] = None) -> str:
    """获取玩家角色，优先读取 roles 映射，其次读取对象属性。"""
    name = get_player_name(player)
    if roles and name in roles:
        return roles[name]
    if isinstance(player, dict):
        return str(player.get("role", "未知"))
    return str(getattr(player, "role", "未知"))


def get_chinese_name(
    character: Optional[str] = None,
    used_names: Optional[Sequence[str]] = None,
) -> str:
    """获取中文角色名；如果提供 used_names，会尽量避免重复。"""
    if character and character in CHINESE_NAMES:
        return character

    used = set(used_names or [])
    candidates = [name for name in CHINESE_NAMES if name not in used]
    return random.choice(candidates or CHINESE_NAMES)


def format_player_list(
    players: Sequence[Any],
    show_roles: bool = False,
    roles: Optional[Dict[str, str]] = None,
) -> str:
    """格式化玩家列表为中文显示。"""
    if not players:
        return "无玩家"

    formatted = []
    for player in players:
        name = get_player_name(player)
        if show_roles:
            formatted.append(f"{name}({get_player_role(player, roles)})")
        else:
            formatted.append(name)

    return "、".join(formatted)


def format_player_list_str(players: Sequence[str]) -> str:
    """格式化玩家姓名列表。"""
    if not players:
        return "无人"
    return "、".join(players)


def normalize_vote_target(target: Optional[str]) -> str:
    """规范化投票目标。"""
    if target is None:
        return NO_VOTE

    target = str(target).strip()
    return target if target else NO_VOTE


def majority_vote_cn(
    votes: Dict[str, str],
    allow_no_vote: bool = False,
) -> Tuple[str, int]:
    """中文版多数投票统计。

    返回 `(目标, 票数)`。如果最高票平票，目标会返回 `平票：A、B`。
    """
    if not votes:
        return "无人", 0

    normalized_votes = [
        normalize_vote_target(target)
        for target in votes.values()
    ]
    if not allow_no_vote:
        normalized_votes = [
            target for target in normalized_votes
            if target != NO_VOTE
        ]

    if not normalized_votes:
        return NO_VOTE, 0

    vote_counts = Counter(normalized_votes)
    max_count = max(vote_counts.values())
    top_targets = sorted(
        target for target, count in vote_counts.items()
        if count == max_count
    )

    if len(top_targets) > 1:
        return f"平票：{format_player_list_str(top_targets)}", max_count
    return top_targets[0], max_count


def format_vote_summary_cn(votes: Dict[str, str]) -> str:
    """生成中文投票摘要。"""
    if not votes:
        return "暂无投票。"

    vote_counts = Counter(
        normalize_vote_target(target)
        for target in votes.values()
    )
    summary = [
        f"{target} {count}票"
        for target, count in vote_counts.most_common()
    ]
    detail = "；".join(
        f"{voter} -> {normalize_vote_target(target)}"
        for voter, target in votes.items()
    )
    return f"票型统计：{'、'.join(summary)}。明细：{detail}"


def check_winning_cn(
    alive_players: Sequence[Any],
    roles: Dict[str, str],
) -> Optional[str]:
    """检查中文版游戏胜利条件。"""
    alive_roles = [
        roles.get(get_player_name(player), "村民")
        for player in alive_players
    ]
    werewolf_count = alive_roles.count("狼人")
    villager_count = len(alive_roles) - werewolf_count

    if werewolf_count == 0:
        return "好人阵营胜利！所有狼人已被淘汰！"
    if werewolf_count >= villager_count:
        return "狼人阵营胜利！狼人数量已达到或超过好人！"
    return None


def get_alive_player_names(players: Sequence[Any]) -> List[str]:
    """获取存活玩家姓名。"""
    return [
        get_player_name(player)
        for player in players
        if bool(getattr(player, "alive", True))
    ]


def analyze_speech_pattern(speech: str) -> Dict[str, Any]:
    """分析中文发言模式，返回可用于行为判断的轻量特征。"""
    speech = speech or ""
    analysis = {
        "char_count": len(speech),
        "confidence_keywords": 0,
        "doubt_keywords": 0,
        "attack_keywords": 0,
        "defense_keywords": 0,
        "emotion_score": 0,
        "aggression_level": "低",
    }

    keyword_groups = {
        "confidence_keywords": ["确定", "肯定", "一定", "绝对", "必须", "显然", "铁狼"],
        "doubt_keywords": ["可能", "也许", "或许", "怀疑", "不确定", "感觉", "暂时"],
        "attack_keywords": ["投", "出局", "狼人", "可疑", "矛盾", "狡辩", "冲票"],
        "defense_keywords": ["自证", "解释", "不是", "清白", "好人", "站边"],
    }

    for field, words in keyword_groups.items():
        analysis[field] = sum(speech.count(word) for word in words)

    positive_words = ["支持", "同意", "可信", "合理", "认可"]
    negative_words = ["反对", "不行", "错误", "可疑", "矛盾", "怀疑"]
    analysis["emotion_score"] = (
        sum(speech.count(word) for word in positive_words)
        - sum(speech.count(word) for word in negative_words)
    )

    attack_score = int(analysis["attack_keywords"])
    if attack_score >= 4:
        analysis["aggression_level"] = "高"
    elif attack_score >= 2:
        analysis["aggression_level"] = "中"

    return analysis


def calculate_suspicion_score(
    player_name: str,
    game_history: Sequence[Dict[str, Any]],
) -> float:
    """根据历史事件计算玩家可疑度，返回 0.0 到 1.0。"""
    score = 0.0

    for event in game_history:
        event_type = event.get("type")
        target = event.get("target")
        player = event.get("player")

        if event_type == "vote" and target == player_name:
            score += 0.25
        elif event_type == "accusation" and target == player_name:
            score += 0.18
        elif event_type == "contradiction" and player == player_name:
            score += 0.22
        elif event_type == "defense" and player == player_name:
            score -= 0.08
        elif event_type == "verified_good" and player == player_name:
            score -= 0.35
        elif event_type == "verified_wolf" and player == player_name:
            score += 0.6

    return round(min(max(score, 0.0), 1.0), 3)


class GameModerator(AgentBase):
    """中文版游戏主持人。"""

    def __init__(self, name: str = "游戏主持人") -> None:
        try:
            super().__init__(name=name)
        except TypeError:
            super().__init__()
            self.name = name

        self.game_log: List[str] = []

    async def announce(self, content: str) -> Msg:
        """发布游戏公告。"""
        msg = Msg(
            name=self.name,
            content=f"📢 {content}",
            role="system",
        )
        self.game_log.append(content)

        printer = getattr(self, "print", None)
        if callable(printer):
            printed = printer(msg)
            if inspect.isawaitable(printed):
                await printed

        return msg

    async def night_announcement(self, round_num: int) -> Msg:
        """夜晚阶段公告。"""
        return await self.announce(f"🌙 第{round_num}夜降临，天黑请闭眼。")

    async def day_announcement(self, round_num: int) -> Msg:
        """白天阶段公告。"""
        return await self.announce(f"☀️ 第{round_num}天天亮了，请大家睁眼。")

    async def death_announcement(self, dead_players: Sequence[str]) -> Msg:
        """死亡公告。"""
        if not dead_players:
            content = "昨夜平安无事，无人死亡。"
        else:
            content = f"昨夜，{format_player_list_str(dead_players)}不幸遇害。"
        return await self.announce(content)

    async def vote_result_announcement(
        self,
        voted_out: str,
        vote_count: int,
    ) -> Msg:
        """投票结果公告。"""
        if voted_out.startswith("平票"):
            content = f"投票结果：{voted_out}，最高{vote_count}票，本轮无人出局。"
        elif voted_out == NO_VOTE:
            content = "投票结果：无人获得有效票，本轮无人出局。"
        else:
            content = f"投票结果：{voted_out}以{vote_count}票被淘汰出局。"
        return await self.announce(content)

    async def game_over_announcement(self, winner: str) -> Msg:
        """游戏结束公告。"""
        return await self.announce(f"🎉 游戏结束！{winner}")


async def handle_interrupt(*args: Any, **kwargs: Any) -> Msg:
    """处理游戏中断。"""
    return Msg(
        name="系统",
        content="游戏被中断。",
        role="system",
    )
