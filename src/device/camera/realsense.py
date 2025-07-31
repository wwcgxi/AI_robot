# -*- coding: utf-8 -*-

# Form implementation generated from reading ui file 'connect_me.ui'
#
# Created by: PyQt5 UI code generator 5.11.3
#
# WARNING! All changes made in this file will be lost!
# 导入程序运行必须模块
import warnings

warnings.filterwarnings("ignore", category=DeprecationWarning)
import sys
import pyrealsense2 as rs
import numpy as np
import cv2


class Realsense:
    def __init__(self, parent=None):
        self.camera_signal = False
        self.camera_stop = False
        self.pipeline = rs.pipeline()
        self.depth_intrinsic = None
        self.color_image = None
        self.depth_image = None
        self.align = None

    def stop_camera(self):
        self.camera_stop = True

    def save_picture(self):
        self.camera_signal = True

    def stop_pipeline(self):
        self.pipeline.stop()


    def start_pipeline(self, width, height, fps):
        # print("into start_pipeline")
        config = rs.config()
        config.enable_stream(rs.stream.depth, width, height, rs.format.z16, fps)
        config.enable_stream(rs.stream.color, width, height, rs.format.bgr8, fps)
        # 启动相机
        # print("start..")
        self.pipeline.start(config)
        # print("end..")
        align_to = rs.stream.color
        self.align = rs.align(align_to)

    def start_rs_camera(self):
        # 等待一帧数据
        frames = self.pipeline.wait_for_frames()
        processed = self.align.process(frames)
        depth_frame = processed.get_depth_frame()
        color_frame = processed.get_color_frame()
        self.depth_intrinsic = depth_frame.profile.as_video_stream_profile().intrinsics
        # print("self.depth_intrin: {}".format(self.depth_intrinsic))
        # 将帧数据转换为 numpy 数组····
        self.depth_image = np.asanyarray(depth_frame.get_data())
        self.color_image = np.asanyarray(color_frame.get_data())
        # 可选：对图像进行一些处理，例如将深度图像转换为伪彩色图像

        # 以元组形式返回深度图像和彩色图像
        return self.depth_image, self.color_image

    def get_color_matrix(self):
        return self.color_image

    def get_depth_matrix(self):
        return self.depth_image

    def get_depth_intrinsic(self):
        return self.depth_intrinsic

    def open_camera(self, width, height, fps):
        # 创建一个 RealSense 管道对象
        pipeline = rs.pipeline()
        # 创建一个配置对象
        config = rs.config()
        # 启用深度流
        config.enable_stream(rs.stream.depth, width, height, rs.format.z16, fps)
        # 启用彩色流
        config.enable_stream(rs.stream.color, width, height, rs.format.bgr8, fps)
        # 启动管道并应用配置
        pipeline.start(config)
        # 定义对齐流，将深度流对齐到彩色流
        align_to = rs.stream.color
        align = rs.align(align_to)

        try:
            while True:
                # Wait for a coherent pair of frames: depth and color
                frames = pipeline.wait_for_frames()
                processed = align.process(frames)
                depth_frame = processed.get_depth_frame()
                color_frame = processed.get_color_frame()
                if not depth_frame or not color_frame:
                    continue
                # Convert images to numpy arrays
                depth_image = np.asanyarray(depth_frame.get_data())
                color_image = np.asanyarray(color_frame.get_data())
                # Apply colormap on depth image (image must be converted to 8-bit per pixel first)
                depth_colormap = cv2.applyColorMap(cv2.convertScaleAbs(depth_image, alpha=0.03), cv2.COLORMAP_JET)
                # Show images
                resized_color_image = cv2.resize(color_image, None, fx=0.45, fy=0.45, interpolation=cv2.INTER_AREA)
                cv2.imshow('color', resized_color_image)
                # cv2.imshow('depth', depth_colormap)
                if self.camera_signal == True:
                    self.camera_signal = False
                    count = 0
                    # 生成图像文件名
                    color_filename = f"color_image_{count}.png"
                    depth_filename = f"depth_image_{count}.png"
                    # 保存图像

                    cv2.imwrite(color_filename, color_image)
                    print("color_filename=", color_filename)
                    cv2.imwrite(depth_filename, depth_colormap)
                    print("depth_filename=", depth_filename)
                cv2.waitKey(1)
                if self.camera_stop == True:
                    break
        except Exception as e:
            print(f"An error occurred: {e}")
        finally:
            # 停止捕获视频并关闭窗口
            pipeline.stop()
            cv2.destroyAllWindows()


if __name__ == '__main__':
    camera = Realsense()
    camera.open_camera(640, 480, 60)
