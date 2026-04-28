import serial
import serial.tools.list_ports
from PyQt5.QtCore import QThread, pyqtSignal, QTimer
from collections import deque

class SerialPortThread(QThread):
    data_received = pyqtSignal(bytes)
    error_occurred = pyqtSignal(str)
    
    def __init__(self):
        super().__init__()
        self.serial_port = None
        self.running = False
        self.port_name = ''
        self.baudrate = 9600
        self.bytesize = 8
        self.parity = 'N'
        self.stopbits = 1
        self.timeout = 0.1
        self.read_buffer_size = 4096
    
    @staticmethod
    def get_available_ports():
        ports = serial.tools.list_ports.comports()
        port_list = []
        for port in ports:
            port_list.append({
                'device': port.device,
                'description': port.description,
                'hwid': port.hwid
            })
        return port_list
    
    def set_parameters(self, port_name, baudrate, bytesize=8, parity='N', stopbits=1):
        self.port_name = port_name
        self.baudrate = baudrate
        self.bytesize = bytesize
        self.parity = parity
        self.stopbits = stopbits
    
    def open_port(self):
        try:
            if self.serial_port and self.serial_port.is_open:
                self.close_port()
            
            self.serial_port = serial.Serial(
                port=self.port_name,
                baudrate=self.baudrate,
                bytesize=self.bytesize,
                parity=self.parity,
                stopbits=self.stopbits,
                timeout=self.timeout
            )
            self.running = True
            self.start()
            return True, "串口打开成功"
        except serial.SerialException as e:
            return False, f"串口打开失败: {str(e)}"
    
    def close_port(self):
        self.running = False
        if self.serial_port:
            if self.serial_port.is_open:
                self.serial_port.close()
            self.serial_port = None
        if self.isRunning():
            self.wait()
    
    def is_open(self):
        return self.serial_port and self.serial_port.is_open
    
    def run(self):
        while self.running and self.serial_port and self.serial_port.is_open:
            try:
                data = self.serial_port.read(self.read_buffer_size)
                if data:
                    self.data_received.emit(data)
            except serial.SerialException as e:
                self.error_occurred.emit(f"串口读取错误: {str(e)}")
                break
            except Exception as e:
                self.error_occurred.emit(f"未知错误: {str(e)}")
                break


class ByteBuffer:
    def __init__(self, encoding='gbk', max_size=65536):
        self.encoding = encoding
        self.max_size = max_size
        self.buffer = deque()
        self.total_bytes = 0
    
    def append(self, data: bytes):
        if self.total_bytes + len(data) > self.max_size:
            overflow = self.total_bytes + len(data) - self.max_size
            while overflow > 0 and self.buffer:
                old_data = self.buffer.popleft()
                if len(old_data) <= overflow:
                    overflow -= len(old_data)
                    self.total_bytes -= len(old_data)
                else:
                    self.buffer.appendleft(old_data[overflow:])
                    self.total_bytes -= overflow
                    overflow = 0
        
        self.buffer.append(data)
        self.total_bytes += len(data)
    
    def get_all_bytes(self) -> bytes:
        return b''.join(self.buffer)
    
    def decode_text(self) -> str:
        all_bytes = self.get_all_bytes()
        try:
            text = all_bytes.decode(self.encoding, errors='replace')
            return text
        except Exception:
            return all_bytes.decode('utf-8', errors='replace')
    
    def to_hex_string(self, separator=' ') -> str:
        all_bytes = self.get_all_bytes()
        return separator.join(f'{b:02X}' for b in all_bytes)
    
    def clear(self):
        self.buffer.clear()
        self.total_bytes = 0
    
    def __len__(self):
        return self.total_bytes


class TimerSender:
    def __init__(self, serial_thread):
        self.serial_thread = serial_thread
        self.timer = QTimer()
        self.timer.timeout.connect(self.send_data)
        self.send_data_func = None
        self.interval = 1000
        self.enabled = False
    
    def set_interval(self, interval_ms):
        self.interval = interval_ms
        if self.timer.isActive():
            self.timer.start(self.interval)
    
    def set_send_func(self, func):
        self.send_data_func = func
    
    def start(self):
        if self.send_data_func:
            self.timer.start(self.interval)
            self.enabled = True
    
    def stop(self):
        self.timer.stop()
        self.enabled = False
    
    def send_data(self):
        if self.send_data_func:
            self.send_data_func()
