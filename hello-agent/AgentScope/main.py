# -*- coding: utf-8 -*-
"""
三国狼人杀 - 基于 AgentScope 的中文版狼人杀游戏。

本文件合并了：
- 结构化输出模型
- 游戏玩家创建
- 夜晚/白天流程
- 主函数入口
"""

import asyncio
import json
import os
import random
from typing import Any, Dict, List, Literal, Optional, Sequence

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv() -> bool:
        return False

from pydantic import BaseModel, Field

from agentscope.agent import AgentBase, ReActAgent
from agentscope.formatter import DeepSeekMultiAgentFormatter
from agentscope.message import Msg
from agentscope.model import OpenAIChatModel
from agentscope.pipeline import MsgHub, fanout_pipeline, sequential_pipeline

from game_roles import GameRoles
from prompt import ChinesePrompts
from utils import (
    MAX_DISCUSSION_ROUND,
    MAX_GAME_ROUND,
    NO_VOTE,
    GameModerator,
    check_winning_cn,
    format_player_list,
    format_vote_summary_cn,
    get_chinese_name,
    get_player_name,
    majority_vote_cn,
)


load_dotenv()


class DiscussionModelCN(BaseModel):
    """中文版讨论输出格式。"""

    reach_agreement: bool = Field(description="是否已达成明确意见")
    confidence_level: int = Field(description="对当前推理的信心程度，1-10", ge=1, le=10)
    stance: str = Field(description="当前立场，例如支持、反对、怀疑、观望、自保")
    target: str = Field(description="当前主要目标玩家名；没有目标则为空字符串", default="")
    public_speech: str = Field(description="公开发言内容，需要符合三国人物性格")
    key_evidence: Optional[str] = Field(description="支持观点的关键证据", default=None)


class WitchActionModelCN(BaseModel):
    """中文版女巫行动模型。"""

    use_antidote: bool = Field(description="是否使用解药救人", default=False)
    use_poison: bool = Field(description="是否使用毒药杀人", default=False)
    target_name: Optional[str] = Field(description="毒药目标玩家姓名；不用毒药则为空", default=None)
    action_reason: Optional[str] = Field(description="行动理由", default=None)


class WerewolfKillModelCN(BaseModel):
    """中文版狼人击杀模型。"""

    target: str = Field(description="要击杀的玩家姓名")
    kill_strategy: str = Field(description="击杀策略说明")
    team_coordination: Optional[str] = Field(description="与狼队友的配合计划", default=None)


class GameAnalysisModelCN(BaseModel):
    """中文版游戏分析模型。"""

    suspected_werewolves: List[str] = Field(description="怀疑的狼人名单", default_factory=list)
    trusted_players: List[str] = Field(description="信任的玩家名单", default_factory=list)
    key_clues: List[str] = Field(description="关键线索列表", default_factory=list)
    next_strategy: str = Field(description="下一步策略")


def _name_literal(agents: Sequence[AgentBase], include_no_vote: bool = False) -> Any:
    """根据当前玩家列表生成 Pydantic 可用的动态 Literal 类型。"""
    names = [get_player_name(agent) for agent in agents]
    if include_no_vote:
        names.append(NO_VOTE)
    if not names:
        names = [NO_VOTE]
    return Literal.__getitem__(tuple(names))


def get_vote_model_cn(agents: Sequence[AgentBase]) -> type[BaseModel]:
    """获取中文版投票模型。"""
    vote_type = _name_literal(agents, include_no_vote=True)

    class VoteModelCN(BaseModel):
        """中文版投票输出格式。"""

        vote: vote_type = Field(description="你要投票淘汰的玩家姓名；也可以选择弃票")
        reason: str = Field(description="投票理由，简要说明为什么选择此人")
        suspicion_level: int = Field(description="对被投票者的怀疑程度，1-10", ge=1, le=10)

    return VoteModelCN


def get_seer_model_cn(agents: Sequence[AgentBase]) -> type[BaseModel]:
    """获取中文版预言家查验模型。"""
    target_type = _name_literal(agents)

    class SeerModelCN(BaseModel):
        """中文版预言家查验格式。"""

        target: target_type = Field(description="要查验的玩家姓名")
        check_reason: str = Field(description="查验此人的原因")
        priority_level: int = Field(description="查验优先级，1-10", ge=1, le=10)

    return SeerModelCN


def get_hunter_model_cn(agents: Sequence[AgentBase]) -> type[BaseModel]:
    """获取中文版猎人开枪模型。"""
    target_type = _name_literal(agents)

    class HunterModelCN(BaseModel):
        """中文版猎人开枪格式。"""

        shoot: bool = Field(description="是否使用开枪技能")
        target: Optional[target_type] = Field(description="开枪目标玩家姓名；不开枪则为空", default=None)
        shoot_reason: Optional[str] = Field(description="开枪理由", default=None)

    return HunterModelCN


class ThreeKingdomsWerewolfGame:
    """三国狼人杀游戏主类。"""

    def __init__(
        self,
        player_count: int = 6,
        model_name: Optional[str] = None,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> None:
        self.player_count = player_count
        self.model_name = model_name or os.getenv("LLM_MODEL_ID")
        self.api_key = api_key or os.getenv("LLM_API_DEEPSEEK_KEY")
        self.base_url = base_url or os.getenv("LLM_BASE_URL")

        self.players: Dict[str, ReActAgent] = {}
        self.roles: Dict[str, str] = {}
        self.moderator = GameModerator()
        self.alive_players: List[ReActAgent] = []
        self.werewolves: List[ReActAgent] = []
        self.villagers: List[ReActAgent] = []
        self.seer: List[ReActAgent] = []
        self.witch: List[ReActAgent] = []
        self.hunter: List[ReActAgent] = []

        self.witch_has_antidote = True
        self.witch_has_poison = True

    def _validate_config(self) -> None:
        missing = []
        if not self.model_name:
            missing.append("LLM_MODEL_ID")
        if not self.api_key:
            missing.append("LLM_API_DEEPSEEK_KEY")
        if not self.base_url:
            missing.append("LLM_BASE_URL")
        if missing:
            raise ValueError(f"请在 .env 中设置环境变量：{', '.join(missing)}")
        if self.player_count < 4:
            raise ValueError("玩家数量至少需要 4 人")

    def _create_model(self) -> OpenAIChatModel:
        return OpenAIChatModel(
            model_name=self.model_name,
            api_key=self.api_key,
            client_kwargs={
                "base_url": self.base_url,
            },
        )

    async def create_player(self, role: str, character: str) -> ReActAgent:
        """创建具有三国人物性格和狼人杀身份的玩家。"""
        name = get_chinese_name(character, used_names=self.players.keys())
        self.roles[name] = role

        agent = ReActAgent(
            name=name,
            sys_prompt=ChinesePrompts.get_role_prompt(role, character),
            model=self._create_model(),
            formatter=DeepSeekMultiAgentFormatter(),
        )
        setattr(agent, "role", role)
        setattr(agent, "character", character)
        setattr(agent, "alive", True)

        identity_msg = await self.moderator.announce(
            f"【{name}】你的三国人物是{character}，狼人杀身份是{GameRoles.get_role_desc(role)}。"
            f"技能：{GameRoles.get_role_ability(role)}"
        )
        await agent.observe(identity_msg)

        self.players[name] = agent
        return agent

    async def setup_game(self) -> None:
        """设置游戏玩家、角色和阵营。"""
        self._validate_config()
        print("🎮 开始设置三国狼人杀游戏...")

        roles = GameRoles.get_standard_setup(self.player_count)
        if not GameRoles.validate_setup(roles):
            raise ValueError(f"角色配置不可玩：{roles}")

        characters = random.sample(GameRoles.get_available_characters(), self.player_count)
        random.shuffle(roles)

        for role, character in zip(roles, characters):
            agent = await self.create_player(role, character)
            self.alive_players.append(agent)

            if role == "狼人":
                self.werewolves.append(agent)
            elif role == "预言家":
                self.seer.append(agent)
            elif role == "女巫":
                self.witch.append(agent)
            elif role == "猎人":
                self.hunter.append(agent)
            else:
                self.villagers.append(agent)

        await self.moderator.announce(
            f"三国狼人杀游戏开始！参与者：{format_player_list(self.alive_players)}"
        )
        print(f"✅ 游戏设置完成，共 {len(self.alive_players)} 名玩家")

    def _alive_non_werewolf_names(self) -> List[str]:
        wolf_names = {wolf.name for wolf in self.werewolves}
        return [
            player.name
            for player in self.alive_players
            if player.name not in wolf_names
        ]

    def _get_metadata(self, msg: Optional[Msg]) -> Dict[str, Any]:
        if msg is None:
            return {}
        metadata = getattr(msg, "metadata", None)
        return metadata if isinstance(metadata, dict) else {}

    def _get_msg_text(self, msg: Optional[Msg]) -> str:
        """提取 Agent 回复文本。"""
        if msg is None:
            return ""
        if hasattr(msg, "get_text_content"):
            text = msg.get_text_content()
            if text:
                return str(text)

        content = getattr(msg, "content", "")
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts = []
            for block in content:
                if isinstance(block, str):
                    parts.append(block)
                elif isinstance(block, dict):
                    parts.append(str(block.get("text", "")))
                else:
                    parts.append(str(getattr(block, "text", "")))
            return "".join(parts)
        return str(content)

    def _extract_json_payload(self, text: str) -> Dict[str, Any]:
        """从回复中提取 JSON 对象。"""
        text = text.strip()
        if text.startswith("```"):
            lines = text.splitlines()
            if lines and lines[-1].strip() == "```":
                text = "\n".join(lines[1:-1]).strip()

        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            text = text[start:end + 1]

        payload = json.loads(text)
        if not isinstance(payload, dict):
            raise ValueError("JSON 输出必须是对象。")
        return payload

    def _validate_json_model(
        self,
        payload: Dict[str, Any],
        model_cls: type[BaseModel],
    ) -> Dict[str, Any]:
        """用 Pydantic 校验 JSON，并转成 dict。"""
        if hasattr(model_cls, "model_validate"):
            obj = model_cls.model_validate(payload)
            return obj.model_dump()

        obj = model_cls.parse_obj(payload)
        return obj.dict()

    async def _ask_json(
        self,
        agent: ReActAgent,
        instruction: str,
        model_cls: type[BaseModel],
        fallback: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """向 agent 请求 JSON。

        这里故意使用一次性临时 Agent，避免长历史和上一阶段 schema
        干扰当前阶段的 JSON 输出。
        """
        schema = model_cls.model_json_schema() if hasattr(model_cls, "model_json_schema") else model_cls.schema()
        required_fields = schema.get("required", [])
        role = getattr(agent, "role", self.roles.get(agent.name, "未知"))
        character = getattr(agent, "character", agent.name)
        action_agent = ReActAgent(
            name=f"{agent.name}_json",
            sys_prompt=(
                f"你是{character}，狼人杀身份是{role}。\n"
                "你正在进行三国狼人杀的一个独立行动判定。\n"
                "你必须完全忽略旧阶段的输出格式，只遵守当前 schema。\n"
                "你必须只输出一个合法 JSON 对象，不要输出 Markdown，不要输出代码块，不要解释。\n"
            ),
            model=self._create_model(),
            formatter=DeepSeekMultiAgentFormatter(),
            max_iters=1,
        )
        prompt = Msg(
            name="游戏主持人",
            role="user",
            content=(
                f"{instruction}\n\n"
                f"当前阶段 schema 名称：{model_cls.__name__}\n"
                f"必须包含字段：{json.dumps(required_fields, ensure_ascii=False)}\n"
                "你必须只输出一个合法 JSON 对象。\n"
                "禁止输出上一阶段字段，除非它们也出现在当前 schema 中。\n"
                "JSON 必须符合以下 schema：\n"
                f"{json.dumps(schema, ensure_ascii=False)}"
            ),
        )

        for attempt in range(2):
            try:
                reply = await action_agent(prompt)
                payload = self._extract_json_payload(self._get_msg_text(reply))
                return self._validate_json_model(payload, model_cls)
            except Exception as exc:
                if attempt == 0:
                    prompt = Msg(
                        name="游戏主持人",
                        role="user",
                        content=(
                            f"你的上一轮 JSON 无效，错误是：{exc}\n"
                            f"请立刻重新输出一个符合 {model_cls.__name__} 的合法 JSON 对象。\n"
                            f"必须包含字段：{json.dumps(required_fields, ensure_ascii=False)}\n"
                            f"schema：{json.dumps(schema, ensure_ascii=False)}\n"
                            "只输出 JSON，不要解释。"
                        ),
                    )
                    continue

                print(f"⚠️ {agent.name} 的 JSON 回复无效：{exc}")
                return fallback or {}

        return fallback or {}

    def _is_alive_name(self, name: Optional[str]) -> bool:
        return bool(name) and any(player.name == name for player in self.alive_players)

    async def werewolf_phase(self, round_num: int) -> Optional[str]:
        """狼人夜晚击杀阶段。"""
        if not self.werewolves:
            return None

        valid_targets = self._alive_non_werewolf_names()
        if not valid_targets:
            return None

        announcement = await self.moderator.announce(
            f"🐺 狼人请睁眼。存活好人目标：{format_player_list(valid_targets)}"
        )
        async with MsgHub(self.werewolves, announcement=announcement, enable_auto_broadcast=True) as hub:
            for _ in range(MAX_DISCUSSION_ROUND):
                for wolf in self.werewolves:
                    await self._ask_json(
                        wolf,
                        "请作为狼人阵营成员参与夜晚讨论，分析今晚应该击杀谁。",
                        DiscussionModelCN,
                        fallback={
                            "reach_agreement": False,
                            "confidence_level": 3,
                            "stance": "观望",
                            "target": "",
                            "public_speech": "此事仍需再观其变。",
                            "key_evidence": "暂无稳定证据。",
                        },
                    )

            hub.set_auto_broadcast(False)
            await self.moderator.announce("请选择今晚要击杀的玩家。")
            kill_actions = []
            for wolf in self.werewolves:
                action = await self._ask_json(
                    wolf,
                    f"请从以下目标中选择今晚要击杀的玩家：{format_player_list(valid_targets)}。",
                    WerewolfKillModelCN,
                    fallback={
                        "target": random.choice(valid_targets),
                        "kill_strategy": "默认选择一个存活好人目标。",
                        "team_coordination": None,
                    },
                )
                kill_actions.append(action)

        votes: Dict[str, str] = {}
        for wolf, action in zip(self.werewolves, kill_actions):
            target = action.get("target")
            if target not in valid_targets:
                target = random.choice(valid_targets)
                print(f"⚠️ {wolf.name} 的击杀目标无效，随机改为 {target}")
            votes[wolf.name] = str(target)

        killed_player, _ = majority_vote_cn(votes)
        return killed_player if self._is_alive_name(killed_player) else None

    async def seer_phase(self) -> None:
        """预言家查验阶段。"""
        if not self.seer:
            return

        seer_agent = self.seer[0]
        candidates = [
            player for player in self.alive_players
            if player.name != seer_agent.name
        ]
        if not candidates:
            return

        await self.moderator.announce("🔮 预言家请睁眼，选择要查验的玩家。")
        check_action = await self._ask_json(
            seer_agent,
            f"请从以下玩家中选择一名查验身份：{format_player_list(candidates)}。",
            get_seer_model_cn(candidates),
            fallback={
                "target": random.choice(candidates).name,
                "check_reason": "默认查验一名存活玩家。",
                "priority_level": 5,
            },
        )
        target_name = check_action.get("target")

        if not self._is_alive_name(target_name):
            print("⚠️ 预言家查验目标无效，跳过此阶段")
            return

        target_role = self.roles.get(str(target_name), "村民")
        result_text = f"查验结果：{target_name}是{'狼人' if target_role == '狼人' else '好人'}。"
        await seer_agent.observe(await self.moderator.announce(result_text))

    async def witch_phase(self, killed_player: Optional[str]) -> tuple[Optional[str], Optional[str]]:
        """女巫救人/毒人阶段。"""
        if not self.witch:
            return killed_player, None

        witch_agent = self.witch[0]
        await self.moderator.announce("🧙 女巫请睁眼。")
        death_info = f"今晚 {killed_player} 被狼人击杀。" if killed_player else "今晚平安无事。"
        await witch_agent.observe(await self.moderator.announce(death_info))

        action = await self._ask_json(
            witch_agent,
            (
                f"女巫行动阶段。当前死亡信息：{death_info} "
                f"解药可用：{self.witch_has_antidote}；毒药可用：{self.witch_has_poison}。"
            ),
            WitchActionModelCN,
            fallback={
                "use_antidote": False,
                "use_poison": False,
                "target_name": None,
                "action_reason": "默认不使用药水。",
            },
        )

        saved_player = None
        poisoned_player = None

        if action.get("use_antidote") and self.witch_has_antidote and killed_player:
            saved_player = killed_player
            self.witch_has_antidote = False
            await witch_agent.observe(await self.moderator.announce(f"你使用解药救了 {killed_player}。"))

        poison_target = action.get("target_name")
        if action.get("use_poison") and self.witch_has_poison and self._is_alive_name(poison_target):
            poisoned_player = str(poison_target)
            self.witch_has_poison = False
            await witch_agent.observe(await self.moderator.announce(f"你使用毒药毒杀了 {poisoned_player}。"))

        final_killed = None if saved_player else killed_player
        return final_killed, poisoned_player

    async def hunter_phase(self, dead_name: Optional[str]) -> Optional[str]:
        """猎人死亡后开枪阶段。"""
        if not dead_name or not self.hunter:
            return None

        hunter_agent = self.hunter[0]
        if hunter_agent.name != dead_name:
            return None

        candidates = [
            player for player in self.alive_players
            if player.name != hunter_agent.name
        ]
        if not candidates:
            return None

        await self.moderator.announce(f"🏹 猎人 {hunter_agent.name} 可以发动技能。")
        action = await self._ask_json(
            hunter_agent,
            f"猎人出局阶段。你可以选择是否开枪，候选目标：{format_player_list(candidates)}。",
            get_hunter_model_cn(candidates),
            fallback={
                "shoot": False,
                "target": None,
                "shoot_reason": "默认不开枪。",
            },
        )

        target = action.get("target")
        if action.get("shoot") and self._is_alive_name(target):
            await self.moderator.announce(f"猎人 {hunter_agent.name} 开枪带走了 {target}。")
            return str(target)
        return None

    def update_alive_players(self, dead_players: Sequence[Optional[str]]) -> List[str]:
        """更新存活玩家列表，并返回有效死亡名单。"""
        valid_dead = []
        for dead_name in dead_players:
            if not self._is_alive_name(dead_name):
                continue

            valid_dead.append(str(dead_name))
            if dead_name in self.players:
                setattr(self.players[str(dead_name)], "alive", False)

        if not valid_dead:
            return []

        dead_set = set(valid_dead)
        self.alive_players = [player for player in self.alive_players if player.name not in dead_set]
        self.werewolves = [player for player in self.werewolves if player.name not in dead_set]
        self.villagers = [player for player in self.villagers if player.name not in dead_set]
        self.seer = [player for player in self.seer if player.name not in dead_set]
        self.witch = [player for player in self.witch if player.name not in dead_set]
        self.hunter = [player for player in self.hunter if player.name not in dead_set]
        return valid_dead

    async def day_phase(self, round_num: int) -> Optional[str]:
        """白天讨论和投票阶段。"""
        await self.moderator.day_announcement(round_num)
        announcement = await self.moderator.announce(
            f"现在开始自由讨论。存活玩家：{format_player_list(self.alive_players)}"
        )

        async with MsgHub(self.alive_players, announcement=announcement, enable_auto_broadcast=True) as hub:
            await sequential_pipeline(self.alive_players)

            hub.set_auto_broadcast(False)
            await self.moderator.announce("请投票选择要淘汰的玩家。")
            vote_actions = []
            vote_model = get_vote_model_cn(self.alive_players)
            for player in self.alive_players:
                action = await self._ask_json(
                    player,
                    (
                        f"请从以下玩家中投票选择一名要淘汰的对象，"
                        f"也可以选择{NO_VOTE}：{format_player_list(self.alive_players)}。"
                    ),
                    vote_model,
                    fallback={
                        "vote": NO_VOTE,
                        "reason": "默认弃票。",
                        "suspicion_level": 1,
                    },
                )
                vote_actions.append(action)

        votes: Dict[str, str] = {}
        for player, action in zip(self.alive_players, vote_actions):
            vote = action.get("vote", NO_VOTE)
            if vote != NO_VOTE and not self._is_alive_name(vote):
                vote = NO_VOTE
            votes[player.name] = str(vote)

        await self.moderator.announce(format_vote_summary_cn(votes))
        voted_out, vote_count = majority_vote_cn(votes)
        await self.moderator.vote_result_announcement(voted_out, vote_count)

        if voted_out.startswith("平票") or voted_out == NO_VOTE:
            return None
        return voted_out

    async def run_game(self) -> None:
        """运行游戏主循环。"""
        await self.setup_game()

        for round_num in range(1, MAX_GAME_ROUND + 1):
            print(f"\n🌙 === 第 {round_num} 轮游戏开始 ===")
            await self.moderator.night_announcement(round_num)

            killed_player = await self.werewolf_phase(round_num)
            await self.seer_phase()
            final_killed, poisoned_player = await self.witch_phase(killed_player)

            night_deaths = self.update_alive_players([final_killed, poisoned_player])
            await self.moderator.death_announcement(night_deaths)

            winner = check_winning_cn(self.alive_players, self.roles)
            if winner:
                await self.moderator.game_over_announcement(winner)
                return

            voted_out = await self.day_phase(round_num)
            hunter_shot = await self.hunter_phase(voted_out)
            day_deaths = self.update_alive_players([voted_out, hunter_shot])
            if day_deaths:
                await self.moderator.death_announcement(day_deaths)

            winner = check_winning_cn(self.alive_players, self.roles)
            if winner:
                await self.moderator.game_over_announcement(winner)
                return

            print(f"第 {round_num} 轮结束，存活玩家：{format_player_list(self.alive_players)}")

        await self.moderator.game_over_announcement("达到最大轮数，游戏以平局结束。")


async def main() -> None:
    """主函数。"""
    print("🎮 欢迎来到三国狼人杀！")
    game = ThreeKingdomsWerewolfGame(player_count=6)
    print(f"🤖 当前模型：{game.model_name}")
    print(f"🌐 DeepSeek API 地址：{game.base_url}")

    try:
        await game.run_game()
    except ValueError as exc:
        print(f"❌ 配置错误：{exc}")
    except Exception as exc:
        print(f"❌ 游戏运行出错：{exc}")
        import traceback

        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
