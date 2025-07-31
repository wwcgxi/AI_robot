import math
import os
import time

import cv2
import numpy as np
from typing import List, Dict, Tuple, Optional, Any
from src.device.camera import realsense

class Bottle_cap:
    def __init__(self, parent=None):
        self.camera_signal = False
        self.camera_stop = False
        self.pipeline = realsense.pipeline()
        self.depth_intrinsic = None
        self.color_image = None
        self.depth_image = None
        self.align = None
    def Get_color_from_image(self,img: np.ndarray, x: int, y: int, width: int, height: int) :
        """
            从图像中获取指定矩形区域的平均颜色

            参数:
                img: 输入图像
                x, y: 矩形左上角坐标
                width, height: 矩形宽高

            返回:
                平均颜色(BGR格式)
        """
        if img is None:
            raise ValueError("无法加载图像，请检查路径是否正确")
        if len(img.shape) != 3 or img.shape[2] != 3:
            raise ValueError("输入图像必须是3通道(BGR)的彩色图像")
        # 提取目标区域
        img_h, img_w = img.shape[:2]
        # 边界检查和安全调整
        x = max(0, min(x, img_w - 1))
        y = max(0, min(y, img_h - 1))

        # 确保宽度和高度为正数
        width = max(1, width)
        height = max(1, height)
        # 计算实际可用的区域
        end_x = min(x + width, img_w)
        end_y = min(y + height, img_h)
        actual_width = end_x - x
        actual_height = end_y - y

        # 检查是否有有效区域
        if actual_width <= 0 or actual_height <= 0:
            raise ValueError("指定区域完全超出图像边界")

        # 提取ROI并计算平均颜色
        try:
            roi = img[y:end_y, x:end_x]
            average_color = np.mean(roi, axis=(0, 1))
            return average_color.astype(np.uint8)
        except Exception as e:
            raise RuntimeError(f"提取颜色时发生错误: {str(e)}")


    def get_irregular_region_color(self,img, mask):
        """
        获取图像中不规则区域的平均颜色
        :param img: 输入图像
        :param mask: 输入掩模图像（白色表示目标区域）
        :return: 平均颜色(B, G, R)
        """

        if img is None or mask is None:
            raise ValueError("无法加载图像或掩模，请检查路径是否正确")

        # 确保图像和掩模大小相同
        if img.shape[:2] != mask.shape[:2]:
            raise ValueError("图像和掩模尺寸不匹配")
        # 计算平均颜色（只考虑掩模区域）
        average_color = cv2.mean(img, mask=mask)[:3]

        return tuple(map(int, average_color))

    def detect_circles(self,img: np.ndarray, min_radius: int = 10, max_radius: int = 100) -> Tuple[np.ndarray, List[Tuple[int, int, int]]]:
        """
        使用霍夫变换检测圆形

        参数:
            img: 输入图像
            min_radius: 最小圆半径
            max_radius: 最大圆半径

        返回:
            display_img: 绘制了圆的图像
            circles: 检测到的圆列表[(x, y, radius), ...]
        """

        if img is None:
            raise ValueError("输入图像为空")
        display_img = img.copy()
        # 转换为灰度图像
        # gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        gray = img[:, :, 0]
        _, binary = cv2.threshold(gray, 120, 255, cv2.THRESH_BINARY)
        # 应用高斯模糊以减少噪声
        gray_blurred = cv2.GaussianBlur(binary, (9, 9), 2)
        # cv2.imshow("gray", gray_blurred)
        # cv2.waitKey(0)
        # 使用霍夫圆变换检测圆
        circles = cv2.HoughCircles(gray_blurred,
                                   cv2.HOUGH_GRADIENT,
                                   dp=1,
                                   minDist=20,
                                   param1=50,
                                   param2=30,
                                   minRadius=min_radius,
                                   maxRadius=max_radius)

        # 确保至少检测到一个圆
        circles_detected = []
        if circles is not None:
            # 转换圆的参数为整数
            circles = np.uint16(np.around(circles))
            # 绘制检测到的圆
            for i in circles[0, :]:
                # 绘制外圆
                cv2.circle(display_img, (i[0], i[1]), i[2], (0, 255, 0), 2)
                # 绘制圆心
                cv2.circle(display_img, (i[0], i[1]), 2, (0, 0, 255), 3)
                circles_detected.append((i[0], i[1], i[2]))
        return display_img, circles_detected

    def get_max_inscribed_rectangle(self,circle: Tuple[int, int, int]) -> List[Tuple[int, int]]:
        """
        获取圆的最大内接矩形
        参数:
            circle: 包含圆心坐标和半径的元组 (x, y, radius)
        返回:
            rectangle: 最大内接矩形的四个顶点坐标 [pt1, pt2, pt3, pt4]
        """
        x, y, r = circle
        # 最大内接正方形边长 = 半径 * √2
        half_side = r * math.sqrt(2) / 2

        # 计算四个顶点坐标
        pt1 = (int(x - half_side), int(y - half_side))
        pt2 = (int(x + half_side), int(y - half_side))
        pt3 = (int(x + half_side), int(y + half_side))
        pt4 = (int(x - half_side), int(y + half_side))
        rectangle=[pt1, pt2, pt3, pt4]
        # # 绘制矩形
        # pts = np.array(rectangle, np.int32)
        # pts = pts.reshape((-1, 1, 2))
        # cv2.polylines(out_img, [pts], isClosed=True, color=(255, 0, 0), thickness=2)

        return rectangle


    def classify_color(self,bgr_color: Tuple[int, int, int]) -> str:
        """
        将BGR颜色分类为红、绿或蓝
        参数:
            bgr_color: (B, G, R)格式的颜色值
        返回:
            颜色类别字符串("red", "green"或"blue")
        """
        b, g, r = bgr_color

        # 计算各通道的相对强度
        max_val = max(r, g, b)
        if max_val == 0:  # 避免除以零
            return "black"
        r_ratio = r / max_val
        g_ratio = g / max_val
        b_ratio = b / max_val

        # 分类逻辑
        if r_ratio ==1 and g_ratio < 0.9 and b_ratio < 0.9:
            return "red"
        elif g_ratio ==1 and r_ratio < 0.9 and b_ratio < 0.9:
            return "green"
        elif b_ratio ==1 and r_ratio < 0.9 and g_ratio < 0.9:
            return "blue"
        elif b_ratio > 0.8 and r_ratio > 0.8 and g_ratio > 0.8:
            return "white"
        else:
            return "other"  # 不属于这三种基本色


    def detect_cap_color(self,img: np.ndarray) -> tuple[dict[str, list[Any]], Any]:
        """
            检测圆形区域并获取其最大内接矩形区域的颜色
            参数:
                img: 原始输入图像
            返回:
                circle_info_list: 圆形信息列表
                result_img: 绘制了结果的图像
        """
        if img is None:
            raise ValueError("输入图像为空")
        out_img,circles = self.detect_circles(img, min_radius=35, max_radius=100)
        # 初始化三个分类
        circle_info_dict: Dict[str, List[Dict[str, Any]]] = {
            'white': [],
            'blue': [],
            'other': []
        }
        for idx, circle in enumerate(circles, 1):
            x, y, r = circle
            rectangle = self.get_max_inscribed_rectangle(circle)
            # 计算矩形区域
            pt1, _, pt3, _ = rectangle
            width = pt3[0] - pt1[0]
            height = pt3[1] - pt1[1]
            try:
                average_color = self.Get_color_from_image(img, pt1[0], pt1[1], width, height)
                color_class = self.classify_color(average_color)
                # 添加圆信息到列表
                circle_info = {
                    'num':idx,
                    'center': (x, y),
                    'radius': r,
                    'color_rgb': tuple(average_color),
                    'rectangle': rectangle
                }
                # 按颜色分类存储
                # 根据颜色分类添加到对应列表
                if color_class == 'white':
                    circle_info_dict['white'].append(circle_info)
                elif color_class == 'blue':
                    circle_info_dict['blue'].append(circle_info)
                else:
                    circle_info_dict['other'].append(circle_info)
                # circle_info_dict.append(circle_info)
                # 绘制矩形
                pts = np.array(rectangle, np.int32).reshape((-1, 1, 2))
                cv2.polylines(out_img, [pts], True, (255, 0, 0), 2)
                print(f"圆心坐标：({x}, {y}) ；半径：{r}")
            except Exception as e:
                print(f"处理圆形({x}, {y}, {r})时出错: {str(e)}")
                continue

        # 对每个颜色类别内的圆形进行单独排序，并更新排序序号
        # 排序依据：默认按圆心x坐标升序（从左到右），可根据需求修改key
        # 按固定顺序（white→blue→other）处理每个类别
        ordered_classes = ['white', 'blue', 'other']
        for color in ordered_classes:
            # 对当前类别内的圆形排序（按x坐标升序，可根据需要调整）
            sorted_circles = sorted(
                circle_info_dict[color],
                key=lambda c: (c['center'][0], c['center'][1])
            )

            # 重新编号num（每个类别内从1开始），并添加颜色信息
            for new_num, circle in enumerate(sorted_circles, 1):
                circle['num'] = new_num
                circle['color'] = color  # 明确当前颜色类别
                circle['sorted_num'] = new_num  # 排序后序号与新num一致

            # 更新为排序并重新编号后的列表
            circle_info_dict[color] = sorted_circles
        return circle_info_dict, out_img

    def visualize_detections(self,img: np.ndarray, circle_info: dict[str, list[Dict]]) -> np.ndarray:
        """
            在图像上可视化检测结果

            参数:
                img: 原始图像
                circle_info: 圆形信息列表

            返回:
                标注后的图像
            """
        try:
            result_img = img.copy()
            img_height, img_width = result_img.shape[:2]
            color_mapping = {
                'white': (0, 255, 0),  # 黄色
                'blue': (255,  200,  0),  # 青色
                'other': (0, 0, 255)  # 品红
            }
            text_params = {
                'font': cv2.FONT_HERSHEY_SIMPLEX,
                'scale': 0.7,
                'thickness': 2
            }
            # 用于统计总数量和控制信息显示位置
            total_count = 0
            info_y_offset = 60  # 信息区域起始Y坐标

            # 为每个圆形绘制信息和标注
            for color_class, circles in circle_info.items():
                # 获取当前颜色类别的标注颜色
                draw_color = color_mapping[color_class]
                # 遍历该颜色类别下的所有圆形
                for circle in circles:
                    total_count += 1
                    center = circle['center']
                    radius = circle['radius']
                    num = circle['num']
                    color_rgb = circle['color_rgb']

                    # 绘制圆形和中心点
                    cv2.circle(result_img, center, radius, (0, 255, 255), 2)
                    cv2.circle(result_img, center, 3, (0, 0, 255), -1)

                    # 确定文本颜色（根据背景自动调整）
                    # 确保坐标在图像范围内
                    safe_x = max(0, min(center[0], img_width - 1))
                    safe_y = max(0, min(center[1], img_height - 1))
                    bg_brightness = np.mean(img[safe_y, safe_x])
                    text_color = (0, 255, 0) if bg_brightness < 128 else (0, 0, 255)
                    # text_color = (0, 255, 0) if np.mean(img[center[1], center[0]]) < 128 else (0, 0, 255)

                    # 在圆形旁边添加标签
                    label_pos = (center[0] + radius + 10, center[1])
                    # 确保标签在图像范围内
                    if label_pos[0] + 100 > img_width:
                        label_pos = (center[0] - radius - 100, center[1])
                    cv2.putText(
                        result_img,
                        f"{color_class[0]}{num}",  # 显示颜色首字母+序号，如"白1"、"蓝2"
                        label_pos,
                        text_params['font'],
                        text_params['scale'],
                        text_color,
                        text_params['thickness']
                    )
                    # 在图像顶部添加详细信息
                    # y_offset = 90 * i
                    info_texts = [
                        f"{color_class} C{num}: center = ({center[0]} , {center[1]})",
                        f"radius = {radius}px",
                        f"RGB =({color_rgb[0]} , {color_rgb[1]} , {color_rgb[2]})"
                    ]

                    for j, text in enumerate(info_texts):
                        # 自动换行处理长文本
                        if len(text) > 40:
                            text = text[:40] + "..."
                        # 确保文本在图像范围内
                        if info_y_offset + j * 25 > img_height - 10:
                            break
                        cv2.putText( result_img,
                            text,
                            (10, info_y_offset + j * 25),
                            text_params['font'],
                            text_params['scale'],
                            draw_color,  # 使用当前类别对应的颜色显示文本
                            text_params['thickness']
                        )

                    # 为下一个圆形预留空间
                    info_y_offset += len(info_texts) * 25 + 10
            # 在图像顶部添加统计信息
            stats_text = f"SUM: {total_count}circle (white: {len(circle_info['white'])}, blue: {len(circle_info['blue'])}, other: {len(circle_info['other'])})"
            cv2.putText(
                result_img,
                stats_text,
                (10, 25),
                text_params['font'],
                0.8,
                (0, 255, 255),  # 黄色文本
                2
            )
            return result_img
        except  Exception as e:
            print(f"❌ 显示图像时发生错误: {str(e)}")
            return img

    def Predict_color(self,img:np.ndarray,output_dir: str,flag_save_img=True)-> dict[str, list[Any]] | None:
        """
        批量处理目录中的图像

        参数:
            img: 输入图像(numpy数组)
            output_dir: 输出目录路径
            filename: 输出文件名(不含扩展名)

        返回:
            circle_info: 圆形信息列表，每个元素包含:
                - center: 圆心坐标(x,y)
                - radius: 半径
                - color_rgb: 平均RGB颜色
                - color: 颜色分类结果
            result_img: 标注后的结果图像

        异常:
            会捕获并打印处理过程中的异常
        """

        if img is None:
            print("⚠ 错误: 输入图像无效")
            return None
        if not os.path.exists(output_dir):
            os.makedirs(output_dir, exist_ok=True)

        try:
            # 检测圆形和颜色
            circle_info, result_img = self.detect_cap_color(img)

            if not circle_info:
                print("⚠ 警告: 未检测到任何圆形")
                return None
            # 打印检测结果
            print(circle_info)
            print(f"✅ 检测到 白色{len(circle_info['white'])} 个圆形, 蓝色{len(circle_info['blue'])} 个圆形, 其他色{len(circle_info['other'])} 个圆形")
            # 标注图像
            result_img = self.visualize_detections(result_img, circle_info)
            cv2.imshow("yuan", result_img)
            cv2.waitKey(0)
            if flag_save_img:
                # 保存结果
                # 生成高精度时间戳作为文件名
                timestamp = time.strftime("%Y%m%d_%H%M%S", time.localtime())
                milliseconds = int(round(time.time() * 1000)) % 1000
                output_filename = f"{timestamp}_{milliseconds:03d}_result.png"
                output_path = os.path.join(output_dir, output_filename)
                cv2.imwrite(output_path, result_img)
                print(f"💾 结果已保存到: {output_path}")

            return circle_info

        except Exception as e:
            print(f"❌ 处理图像时发生错误: {str(e)}")
            return None

    def Drug_defect_detection(self,img:np.ndarray):
        '''
        检测瓶装药品缺陷
        :param img:
        :return:
        '''
        # 药片颜色检测
        x1=0
        y1=0
        width1=100
        height1=100
        average_color = self.Get_color_from_image(img, x1, y1, width1, height1)
        color_class = self.classify_color(average_color)
        #药片大小检测
        x2=0
        y2=0
        width2=100
        height2=100
        gray=img[:,:,0]
        roi=gray[x2,y2,width2,height2]
        _,binary=cv2.threshold(roi,50,255,cv2.THRESH_BINARY)
        contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours: return False, 0


    def main(self):
        output_dir = "./out_images/img_out"  # 结果输出目录
        try:
            circle_info = self.Predict_color(self.color_image, output_dir, False)
            return  circle_info
        except Exception as e:
            print(f"程序运行出错: {str(e)}")
            return None

if __name__ == "__main__":
    camera = Bottle_cap()
    camera.main()
