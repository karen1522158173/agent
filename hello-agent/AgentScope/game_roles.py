# -*- coding: utf-8 -*-
"""三国狼人杀角色与人物定义。"""

from __future__ import annotations

from typing import Dict, List


class GameRoles:
    """游戏角色管理类。"""

    ROLES: Dict[str, Dict[str, object]] = {
        "狼人": {
            "description": "狼人",
            "ability": "夜晚与狼人队友协商，选择击杀一名玩家。",
            "win_condition": "狼人数量大于或等于好人数量，或关键好人阵营失去胜利能力。",
            "team": "狼人阵营",
            "night_action": True,
            "public_goal": "白天隐藏身份、制造误导、推动好人被放逐。",
            "private_goal": "保护狼人队友，优先处理预言家、女巫等关键神职。",
        },
        "预言家": {
            "description": "预言家",
            "ability": "每晚可以查验一名玩家的阵营身份。",
            "win_condition": "放逐或消灭所有狼人。",
            "team": "好人阵营",
            "night_action": True,
            "public_goal": "用查验信息建立可信度，引导好人投票。",
            "private_goal": "判断何时公开身份，避免过早暴露导致夜晚被击杀。",
        },
        "女巫": {
            "description": "女巫",
            "ability": "拥有一瓶解药和一瓶毒药；解药可救被狼人击杀的玩家，毒药可毒杀一名玩家。",
            "win_condition": "放逐或消灭所有狼人。",
            "team": "好人阵营",
            "night_action": True,
            "public_goal": "谨慎隐藏身份，通过发言辅助好人判断。",
            "private_goal": "在关键时刻使用药水，避免误救狼人或误毒好人。",
        },
        "猎人": {
            "description": "猎人",
            "ability": "被放逐或死亡时，可以开枪带走一名玩家。",
            "win_condition": "放逐或消灭所有狼人。",
            "team": "好人阵营",
            "night_action": False,
            "public_goal": "通过强势发言压迫狼人，必要时表明开枪威慑。",
            "private_goal": "在出局前锁定最可能的狼人目标。",
        },
        "村民": {
            "description": "村民",
            "ability": "没有夜晚技能，依靠发言、投票和逻辑推理寻找狼人。",
            "win_condition": "放逐或消灭所有狼人。",
            "team": "好人阵营",
            "night_action": False,
            "public_goal": "提供清晰逻辑、识别发言矛盾、配合可信神职投票。",
            "private_goal": "避免被狼人带节奏误投好人。",
        },
        "守护者": {
            "description": "守护者",
            "ability": "每晚可以守护一名玩家，使其免受狼人击杀；通常不能连续两晚守护同一玩家。",
            "win_condition": "放逐或消灭所有狼人。",
            "team": "好人阵营",
            "night_action": True,
            "public_goal": "隐藏守护信息，避免被狼人预判。",
            "private_goal": "判断狼人击杀目标，优先保护关键神职或高价值好人。",
        },
    }

    CHARACTER_TRAITS: Dict[str, Dict[str, str]] = {
        "刘备": {
            "trait": "仁德宽厚，善于团结众人，说话温和有礼。",
            "speech_style": "常以大义、信任、同心协力为核心组织发言。",
            "play_style": "倾向建立联盟、缓和冲突、争取多数人的信任。",
        },
        "关羽": {
            "trait": "忠义刚烈，言辞直接，重情重义。",
            "speech_style": "语气庄重，厌恶狡辩，常用义理压迫对手。",
            "play_style": "倾向保护可信之人，对反复横跳者强硬施压。",
        },
        "张飞": {
            "trait": "豪爽勇猛，说话大声直接，容易冲动。",
            "speech_style": "质问感强，情绪鲜明，常用短句表达判断。",
            "play_style": "倾向主动开团、逼迫他人表态，但需要避免无证据乱冲。",
        },
        "诸葛亮": {
            "trait": "智慧超群，分析透彻，言辞谨慎。",
            "speech_style": "条理清晰，善于分点归纳证据和风险。",
            "play_style": "倾向长期布局，重视投票轨迹、发言矛盾和收益分析。",
        },
        "赵云": {
            "trait": "忠勇双全，沉稳可靠，话语简洁有力。",
            "speech_style": "不夸张、不绕弯，重视事实与行动一致。",
            "play_style": "倾向稳健站边，保护可信核心，反击明显矛盾。",
        },
        "曹操": {
            "trait": "雄才大略，善于权谋，多疑而果断。",
            "speech_style": "言辞犀利，常从动机、收益和局势控制角度分析。",
            "play_style": "倾向试探、分化、抓漏洞，必要时主动带节奏。",
        },
        "司马懿": {
            "trait": "深谋远虑，城府极深，善于隐忍。",
            "speech_style": "表达克制，常用反问、风险提示和延迟判断。",
            "play_style": "倾向隐藏真实意图，等待关键证据后突然发力。",
        },
        "周瑜": {
            "trait": "才华横溢，敏锐自负，分析精准。",
            "speech_style": "优雅但带压迫感，擅长抓住对手细小破绽。",
            "play_style": "倾向主导讨论节奏，逼迫关键人物解释矛盾。",
        },
        "孙权": {
            "trait": "年轻有为，善于制衡，重视稳定。",
            "speech_style": "发言果断但留有余地，常比较各方方案收益。",
            "play_style": "倾向平衡局势，防止单一玩家过度控场。",
        },
        "吕布": {
            "trait": "勇猛自负，重视威慑和即时利益。",
            "speech_style": "强势、直接，常以压迫性语言要求他人表态。",
            "play_style": "倾向用存在感制造压力，但容易被利用为焦点位。",
        },
        "貂蝉": {
            "trait": "聪慧细腻，善于周旋和观察人心。",
            "speech_style": "柔和但有引导性，擅长用问题让别人暴露立场。",
            "play_style": "倾向低调收集信息，在关键时刻影响投票方向。",
        },
    }

    STANDARD_SETUPS: Dict[int, List[str]] = {
        6: ["狼人", "狼人", "预言家", "女巫", "村民", "村民"],
        8: ["狼人", "狼人", "狼人", "预言家", "女巫", "猎人", "村民", "村民"],
        9: ["狼人", "狼人", "狼人", "预言家", "女巫", "猎人", "守护者", "村民", "村民"],
        10: ["狼人", "狼人", "狼人", "预言家", "女巫", "猎人", "守护者", "村民", "村民", "村民"],
    }

    @classmethod
    def get_role_info(cls, role: str) -> Dict[str, object]:
        """获取完整角色信息。"""
        return cls.ROLES.get(role, cls.ROLES["村民"])

    @classmethod
    def get_role_desc(cls, role: str) -> str:
        """获取角色描述。"""
        return str(cls.get_role_info(role).get("description", "未知角色"))

    @classmethod
    def get_role_ability(cls, role: str) -> str:
        """获取角色技能。"""
        return str(cls.get_role_info(role).get("ability", "无特殊技能"))

    @classmethod
    def get_role_team(cls, role: str) -> str:
        """获取角色阵营。"""
        return str(cls.get_role_info(role).get("team", "好人阵营"))

    @classmethod
    def get_win_condition(cls, role: str) -> str:
        """获取角色胜利条件。"""
        return str(cls.get_role_info(role).get("win_condition", "消灭所有狼人"))

    @classmethod
    def has_night_action(cls, role: str) -> bool:
        """判断角色是否拥有夜晚行动。"""
        return bool(cls.get_role_info(role).get("night_action", False))

    @classmethod
    def get_character_info(cls, character: str) -> Dict[str, str]:
        """获取完整三国人物性格信息。"""
        return cls.CHARACTER_TRAITS.get(
            character,
            {
                "trait": "性格稳重，说话得体。",
                "speech_style": "表达清楚，避免过度夸张。",
                "play_style": "根据证据谨慎判断局势。",
            },
        )

    @classmethod
    def get_character_trait(cls, character: str) -> str:
        """获取角色性格特点。"""
        return cls.get_character_info(character)["trait"]

    @classmethod
    def get_character_prompt(cls, character: str) -> str:
        """获取适合拼接进提示词的人物说明。"""
        info = cls.get_character_info(character)
        return (
            f"性格特点：{info['trait']}\n"
            f"说话风格：{info['speech_style']}\n"
            f"游戏倾向：{info['play_style']}"
        )

    @classmethod
    def is_werewolf(cls, role: str) -> bool:
        """判断是否为狼人。"""
        return cls.get_role_team(role) == "狼人阵营"

    @classmethod
    def is_villager_team(cls, role: str) -> bool:
        """判断是否为好人阵营。"""
        return cls.get_role_team(role) == "好人阵营"

    @classmethod
    def get_available_roles(cls) -> List[str]:
        """获取所有可用狼人杀角色。"""
        return list(cls.ROLES.keys())

    @classmethod
    def get_available_characters(cls) -> List[str]:
        """获取所有可用三国人物。"""
        return list(cls.CHARACTER_TRAITS.keys())

    @classmethod
    def validate_setup(cls, roles: List[str]) -> bool:
        """检查角色配置是否基本可玩。"""
        if len(roles) < 4:
            return False

        werewolf_count = sum(1 for role in roles if cls.is_werewolf(role))
        villager_count = len(roles) - werewolf_count
        return werewolf_count >= 1 and villager_count > werewolf_count

    @classmethod
    def get_standard_setup(cls, player_count: int) -> List[str]:
        """获取标准角色配置。"""
        if player_count in cls.STANDARD_SETUPS:
            return cls.STANDARD_SETUPS[player_count].copy()

        if player_count < 4:
            raise ValueError("玩家数量至少需要 4 人。")

        werewolf_count = max(1, player_count // 3)
        roles = ["狼人"] * werewolf_count

        special_roles = ["预言家", "女巫", "猎人", "守护者"]
        remaining = player_count - werewolf_count
        for role in special_roles:
            if remaining <= 0:
                break
            roles.append(role)
            remaining -= 1

        roles.extend(["村民"] * remaining)
        return roles
