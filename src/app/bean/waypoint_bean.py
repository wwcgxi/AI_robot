
from dataclasses import dataclass, field
from typing import List, Dict, Optional
import threading
import os
import json


class CompactJSONEncoder(json.JSONEncoder):
    def __init__(self, *args, **kwargs):
        kwargs["indent"] = 2
        kwargs["separators"] = (",", ": ")
        super().__init__(*args, **kwargs)

    def iterencode(self, o, _one_shot=False):
        for chunk in super().iterencode(o, _one_shot):
            if isinstance(o, (list, tuple)) and chunk in ("[", "]"):
                yield chunk
            elif isinstance(o, dict) and chunk in ("{", "}"):
                yield chunk
            else:
                yield chunk.replace("\n", "").replace("  ", "")

@dataclass
class RightWayPointBean:
    """单臂路点数据结构"""
    right_home: List[float] = field(default_factory=list)
    get_bottle: List[float] = field(default_factory=list)
    get_item: List[float] = field(default_factory=list)
    put_item: List[float] = field(default_factory=list)

@dataclass
class LeftWayPointBean:
    left_home: List[float] = field(default_factory=list)
    get_bottle_cap: List[float] = field(default_factory=list)
    put_bottle: List[float] = field(default_factory=list)
    get_tag: List[float] = field(default_factory=list)
    put_tag: List[float] = field(default_factory=list)

@dataclass
class WayPointManager:
    # 单例模式实现
    _instance = None
    _lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            with cls._lock:
                if not cls._instance:
                    cls._instance = super(WayPointManager, cls).__new__(cls, *args, **kwargs)
        return cls._instance

    def __init__(self):
        """路点管理单例类，包含左右臂所有路点"""
        self.right_arm_waypoint: RightWayPointBean = RightWayPointBean()
        self.left_arm_waypoint: LeftWayPointBean = LeftWayPointBean()

        self.root_dir = os.getenv('su_xin_robot_home')
        self.file_path = "{}\\config\\app_cfg\\waypoint_cfg.json".format(self.root_dir)

    def load_from_dict(self):
        """从字典加载路点数据"""
        data: Dict = self._get_josn_data()
        # 加载右臂路点
        if "right_arm_waypoint" in data:
            right_data = data["right_arm_waypoint"]
            for key, value in right_data.items():
                if hasattr(self.right_arm_waypoint, key):
                    setattr(self.right_arm_waypoint, key, value)

        # 加载左臂路点
        if "left_arm_waypoint" in data:
            left_data = data["left_arm_waypoint"]
            for key, value in left_data.items():
                if hasattr(self.left_arm_waypoint, key):
                    setattr(self.left_arm_waypoint, key, value)

    def to_dict(self) -> Dict:
        """转换为字典，便于序列化"""
        return {
            "right_arm_waypoint": {
                "right_home": self.right_arm_waypoint.right_home,
                "get_bottle": self.right_arm_waypoint.get_bottle,
                "get_item": self.right_arm_waypoint.get_item,
                "put_item": self.right_arm_waypoint.put_item
            },
            "left_arm_waypoint": {
                "left_home": self.left_arm_waypoint.left_home,
                "get_bottle_cap": self.left_arm_waypoint.get_bottle_cap,
                "put_bottle": self.left_arm_waypoint.put_bottle,
                "get_tag": self.left_arm_waypoint.get_tag,
                "put_tag": self.left_arm_waypoint.put_tag
            }
        }

    def _get_josn_data(self):
        try:
            with open(self.file_path, 'r', encoding='utf-8') as f:
                # 加载 JSON 内容为 Python 字典
                json_data = json.load(f)
                print(json_data)
                return json_data
                # 结合之前的路点管理 Bean，可这样加载（假设 WayPointManager 是你定义的管理类）
        except FileNotFoundError:
            print(f"文件 {self.file_path} 未找到")
            return None
        except json.JSONDecodeError:
            print(f"文件 {self.file_path} 内容不是合法的 JSON 格式")
            return None


    def save_to_json(self) -> bool:
        """将路点数据保存为精确格式的JSON文件"""
        try:
            os.makedirs(os.path.dirname(self.file_path), exist_ok=True)

            data = self.to_dict()
            formatted_lines = []
            indent_level = 0
            indent_spaces = 2  # 使用2个空格缩进

            def add_line(content: str):
                """添加带缩进的行"""
                indent = ' ' * (indent_level * indent_spaces)
                formatted_lines.append(f"{indent}{content}")

            # 处理JSON结构的递归函数
            def process_element(key: Optional[str], value, is_last: bool):
                nonlocal indent_level

                # 处理键
                key_str = f'"{key}": ' if key is not None else ''

                if isinstance(value, dict):
                    # 处理字典
                    add_line(f'{key_str}{{')
                    indent_level += 1

                    # 处理字典中的键值对
                    items = list(value.items())
                    for i, (k, v) in enumerate(items):
                        process_element(k, v, i == len(items) - 1)

                    indent_level -= 1
                    end_char = ',' if not is_last else ''
                    add_line(f'}}{end_char}')

                elif isinstance(value, list):
                    # 处理列表（单行显示）
                    elements = ', '.join(map(str, value))
                    end_char = ',' if not is_last else ''
                    add_line(f'{key_str}[{elements}]{end_char}')

                else:
                    # 处理基本类型
                    end_char = ',' if not is_last else ''
                    if isinstance(value, str):
                        add_line(f'{key_str}"{value}"{end_char}')
                    else:
                        add_line(f'{key_str}{value}{end_char}')

            # 开始处理根字典
            add_line('{')
            indent_level += 1
            root_items = list(data.items())
            for i, (k, v) in enumerate(root_items):
                process_element(k, v, i == len(root_items) - 1)
            indent_level -= 1
            add_line('}')

            # 写入文件
            with open(self.file_path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(formatted_lines))

            print(f"路点数据已按指定格式保存到 {self.file_path}")
            return True
        except IOError as e:
            print(f"写入文件 {self.file_path} 失败: {e}")
            return False


if __name__ == '__main__':
    point_manager = WayPointManager()
    point_manager.load_from_dict()
    print(f"shan_xun_print: {point_manager.left_arm_waypoint.home}")
    point_manager.left_arm_waypoint.home = [2, 2, 3, 4, 5, 6]
    point_manager.save_to_json()
