import abc

'''
底层设备对象
'''


class Device(abc.ABC):

    def __init__(self, device_id, device_name, device_type, device_config):
        self.id = device_id
        self.name = device_name
        self.type = device_type
        self.config = device_config

    '''
    初始化设备
    '''

    @abc.abstractmethod
    def init(self):
        pass

    '''
     打开设备
    '''

    @abc.abstractmethod
    def open(self):
        pass

    '''
     关闭设备
    '''

    @abc.abstractmethod
    def close(self):
        pass

    '''
     检测设备是否OK
    '''

    @abc.abstractmethod
    def ready(self):
        pass

    '''
     获取设备状态
    '''

    @abc.abstractmethod
    def status(self):
        pass

    '''
    执行命令
    '''

    @abc.abstractmethod
    def exec_cmd(self):
        pass
