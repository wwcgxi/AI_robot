import math
import os
import time
import cv2
import numpy as np
from typing import List, Dict, Tuple, Any


def get_max_inscribed_rectangle(circle: Tuple[int, int, int]) -> List[Tuple[int, int]]:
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


def classify_color(bgr_color: Tuple[int, int, int]) -> str:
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


class BottleCap:
    def __init__(self):
        self.color_image = None             # 输入图像
        self.dst_img = None                 # 输出图像
        self.display_img = None             # 输出显示图像
        self.detection_result = None        # 输出结果
        self.flag_save_dst = False          # 结果图像存图使能
        self.output_dir = "./out_images"    # 结果图存储路径

    def get_color_from_image(self,  x: int, y: int, width: int, height: int) :
        """
            从图像中获取指定矩形区域的平均颜色

            参数:
                img: 输入图像
                x, y: 矩形左上角坐标
                width, height: 矩形宽高

            返回:
                平均颜色(BGR格式)
        """
        if self.color_image is None:
            raise ValueError("无法加载图像，请检查路径是否正确")
        if len(self.color_image.shape) != 3 or self.color_image.shape[2] != 3:
            raise ValueError("输入图像必须是3通道(BGR)的彩色图像")
        # 提取目标区域
        img_h, img_w = self.color_image.shape[:2]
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
            roi = self.color_image[y:end_y, x:end_x]
            average_color = np.mean(roi, axis=(0, 1))
            return average_color.astype(np.uint8)
        except Exception as e:
            raise RuntimeError(f"提取颜色时发生错误: {str(e)}")


    def get_irregular_region_color(self,mask):
        """
        获取图像中不规则区域的平均颜色
        :param mask: 输入掩模图像（白色表示目标区域）
        :return: 平均颜色(B, G, R)
        """

        if self.color_image is None or mask is None:
            raise ValueError("无法加载图像或掩模，请检查路径是否正确")

        # 确保图像和掩模大小相同
        if self.color_image.shape[:2] != mask.shape[:2]:
            raise ValueError("图像和掩模尺寸不匹配")
        # 计算平均颜色（只考虑掩模区域）
        average_color = cv2.mean(self.color_image, mask=mask)[:3]

        return tuple(map(int, average_color))

    def detect_circles(self, min_radius: int = 10, max_radius: int = 100) -> Tuple[np.ndarray, List[Tuple[int, int, int]]]:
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

        if self.color_image is None:
            raise ValueError("输入图像为空")
        # 转换为灰度图像
        # gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        gray = self.color_image[:, :, 0]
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
                cv2.circle(self.dst_img, (i[0], i[1]), i[2], (0, 255, 0), 2)
                # 绘制圆心
                cv2.circle(self.dst_img, (i[0], i[1]), 2, (0, 0, 255), 3)
                circles_detected.append((i[0], i[1], i[2]))
        return self.dst_img, circles_detected

    def detect_cap_color(self, min_radius: int = 50, max_radius: int = 100) -> tuple[dict[str, list[dict]], np.ndarray]:
        """
            检测圆形区域并获取其最大内接矩形区域的颜色
            参数:
                img: 输入图像(numpy数组)
                min_radius: 检测圆的最小半径
                max_radius: 检测圆的最大半径
            返回:
                tuple: (circle_info_dict, result_img)
                    circle_info_dict: 按颜色分类的圆形信息字典
                    result_img: 绘制了检测结果的图像
        """
        if self.color_image is None:
            raise ValueError("输入图像为空")
        out_img,circles = self.detect_circles(min_radius, max_radius)
        # 初始化三个分类
        circle_info_dict: Dict[str, List[Dict[str, Any]]] = {
            'white': [],
            'blue': [],
            'other': []
        }
        for circle in circles:
            x, y, r = circle
            try:
                rectangle = get_max_inscribed_rectangle(circle)
                # 计算矩形区域
                pt1, _, pt3, _ = rectangle
                width = pt3[0] - pt1[0]
                height = pt3[1] - pt1[1]

                average_color = self.get_color_from_image(pt1[0], pt1[1], width, height)
                color_class = classify_color(average_color)
                # 添加圆信息到列表
                circle_info = {
                    'center': (x, y),
                    'radius': r,
                    'color_rgb': tuple(average_color),
                    'rectangle': rectangle
                }
                # 按颜色分类存储
                circle_info_dict[color_class].append(circle_info)
                # 绘制矩形
                pts = np.array(rectangle, np.int32).reshape((-1, 1, 2))
                cv2.polylines(out_img, [pts], True, (255, 0, 0), 2)
            except Exception as e:
                print(f"处理圆形({x}, {y}, {r})时出错: {str(e)}")
                continue

        # 对每个颜色类别内的圆形进行单独排序，并更新排序序号
        for color in ['white', 'blue', 'other']:
            # 按x坐标(从左到右)，然后按y坐标(从上到下)排序
            sorted_circles = sorted(
                circle_info_dict[color],
                key=lambda c: (c['center'][0], c['center'][1])
            )

            # 更新编号并添加颜色信息
            for idx, circle in enumerate(sorted_circles, 1):
                circle.update({
                    'num': idx,
                    'color': color
                })
            # 更新为排序并重新编号后的列表
            circle_info_dict[color] = sorted_circles
        return circle_info_dict, out_img

    def visualize_detections(self, circle_info: dict[str, list[Dict]]) -> np.ndarray:
        """
            在图像上可视化检测结果
            参数:
                img: 原始图像
                circle_info: 圆形信息列表
            返回:
                标注后的图像
            """
        try:
            img_height, img_width = self.dst_img.shape[:2]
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
                    cv2.circle(self.dst_img, center, radius, (0, 255, 255), 2)
                    cv2.circle(self.dst_img, center, 3, (0, 0, 255), -1)

                    # 确定文本颜色（根据背景自动调整）
                    # 确保坐标在图像范围内
                    safe_x = max(0, min(center[0], img_width - 1))
                    safe_y = max(0, min(center[1], img_height - 1))
                    bg_brightness = np.mean(self.color_image[safe_y, safe_x])
                    text_color = (100, 255, 100) if bg_brightness < 128 else (0, 255, 0)
                    # text_color = (0, 255, 0) if np.mean(img[center[1], center[0]]) < 128 else (0, 0, 255)

                    # 在圆形旁边添加标签
                    label_pos = (center[0] + radius + 10, center[1])
                    # 确保标签在图像范围内
                    if label_pos[0] + 100 > img_width:
                        label_pos = (center[0] - radius - 100, center[1])
                    cv2.putText(
                        self.dst_img,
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
                        cv2.putText( self.dst_img,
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
                self.dst_img,
                stats_text,
                (10, 25),
                text_params['font'],
                0.8,
                (0, 255, 255),  # 黄色文本
                2
            )
            return self.dst_img
        except  Exception as e:
            print(f"❌ 显示图像时发生错误: {str(e)}")
            return self.dst_img

    def predict_color(self, output_dir: str, mode=0)-> dict[str, list[Any]] | None:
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

        if self.color_image is None:
            print("⚠ 错误: 输入图像无效")
            return None
        if not os.path.exists(output_dir):
            os.makedirs(output_dir, exist_ok=True)

        try:
            # 检测圆形和颜色
            if mode==0:  #检测瓶盖
                circle_info, result_img = self.detect_cap_color(min_radius = 80, max_radius = 100)
            else:        #检测label
                circle_info, result_img = self.detect_cap_color(min_radius = 55, max_radius = 75 )

            if not circle_info:
                print("⚠ 警告: 未检测到任何圆形")
                return None
            # 打印检测结果
            print(f"✅ 输出结果{circle_info}")
            print(f"🔍 检测到 白色 {len(circle_info['white'])}个圆形, 蓝色 {len(circle_info['blue'])}个圆形, 其他色 {len(circle_info['other'])}个圆形")
            # 标注图像
            result_img = self.visualize_detections(circle_info)
            # cv2.imshow("yuan", result_img)
            # cv2.waitKey(0)
            if self.flag_save_dst:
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

    def drug_defect_detection(self, output_dir : str):
        """
        检测瓶装药品缺陷
        :param output_dir:输出路径
        :param flag_save_img: 保存图像使能

        :return:
        """
        if self.color_image is None:
            return
        flag = 1
        # 药片颜色检测
        x1=570
        y1=80
        width1=320
        height1=450
        cv2.rectangle(self.dst_img, (x1, y1), (x1 + width1, y1 + height1), (0, 255, 0), 1)
        average_color = self.get_color_from_image(x1, y1, width1, height1)
        color_class = classify_color(average_color)
        #药片大小检测
        x2=570
        y2=270
        width2=320
        height2=260
        cv2.rectangle(self.dst_img, (x2, y2), (x2 + width2, y2 + height2), (250, 250, 0), 2)
        gray=self.color_image[:,:,0]
        roi=gray[y2:y2+height2,x2:x2+width2]
        _,binary=cv2.threshold(roi,50,255,cv2.THRESH_BINARY)
        contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            return None
        # 过滤小轮廓并找到最大轮廓
        min_area = 10
        valid_contours = [cnt for cnt in contours if cv2.contourArea(cnt) > min_area]
        if not valid_contours:
            return None
        # 获取最大轮廓
        max_contour = max(valid_contours, key=cv2.contourArea)
        # # 获取最小外接旋转矩形
        # min_rect = cv2.minAreaRect(max_contour)
        area = cv2.contourArea(max_contour)

        if not contours: return False, 0
        detect_info = {
            'result' : flag,
            'color' : color_class,
            'area' : area
        }
        print(f"✅ 输出结果{detect_info}")
        print(f"🔍 检测到 结果 {detect_info['result']}, 区域颜色 {detect_info['color']}, 异常面积 {detect_info['area']}pixel")
        if self.flag_save_dst:
            # 保存结果
            # 生成高精度时间戳作为文件名
            timestamp = time.strftime("%Y%m%d_%H%M%S", time.localtime())
            milliseconds = int(round(time.time() * 1000)) % 1000
            output_filename = f"{timestamp}_{milliseconds:03d}_result.png"
            output_path = os.path.join(output_dir, output_filename)
            cv2.imwrite(output_path, self.dst_img)
            print(f"💾 结果已保存到: {output_path}")

        return detect_info

    def execute_detection(self, item_index):
        if self.color_image is None:
            print("❌ 请先加载图片")
            return None
        self.dst_img = self.color_image.copy()
        if item_index == 0:     # 检测瓶盖
            output_dir = self.output_dir + "/img_cap"  # 结果输出目录
            self.detection_result  = self.predict_color(output_dir, 0)
        elif item_index == 1:   # 检测Label
            output_dir = self.output_dir + "/img_bottle"  # 结果输出目录
            self.detection_result = self.predict_color(output_dir,1)
        elif item_index == 2:   # 检测药品缺陷
            output_dir = self.output_dir + "/img_defect"  # 结果输出目录
            self.detection_result = self.drug_defect_detection(output_dir)
        self.display_img = cv2.resize(self.dst_img, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
        return self.detection_result


if __name__ == "__main__":
    demo = BottleCap()
    # time.sleep(10)
    input_dir = "./input_images/test"   # 测试图像目录
    demo.flag_save_dst = True           # 开启结果存图使能
    demo.output_dir = "./out_images"
    # 0:瓶盖颜色/位置检测；
    demo.color_image = cv2.imread("D:/TestProgram/Jiangsu_Information/input_images/gaizi_Color.png")
    demo.execute_detection(0)
    cv2.imshow("dst",demo.display_img)
    cv2.waitKey(0)
    # 1：label颜色/位置检测
    demo.color_image = cv2.imread("D:/TestProgram/Jiangsu_Information/input_images/label_Color.png")
    demo.execute_detection(1)
    cv2.imshow("dst",demo.display_img)
    cv2.waitKey(0)
    # 2：药品缺陷检测
    demo.color_image = cv2.imread("D:/TestProgram/Jiangsu_Information/input_images/bottle_Color.png")
    demo.execute_detection(2)
    cv2.imshow("dst",demo.display_img)
    cv2.waitKey(0)


