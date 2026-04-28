from PyQt5.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                             QLabel, QComboBox, QPushButton, QTextEdit, QCheckBox,
                             QSpinBox, QGroupBox, QSplitter, QMessageBox)
from PyQt5.QtCore import Qt, QDateTime, QTimer
from PyQt5.QtGui import QFont, QTextCursor
from core.serial_port import SerialPortThread, TimerSender, ByteBuffer

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.serial_thread = SerialPortThread()
        self.timer_sender = TimerSender(self.serial_thread)
        self.receive_buffer = ByteBuffer(encoding='gbk', max_size=65536)
        
        self.init_ui()
        self.setup_connections()
        self.refresh_ports()
        
        self.serial_thread.data_received.connect(self.on_data_received)
        self.serial_thread.error_occurred.connect(self.on_serial_error)
        self.timer_sender.set_send_func(self.auto_send_data)
        
        self.refresh_timer = QTimer()
        self.refresh_timer.timeout.connect(self.refresh_ports)
        self.refresh_timer.start(2000)
    
    def init_ui(self):
        self.setWindowTitle("串口调试助手")
        self.setMinimumSize(900, 700)
        
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QVBoxLayout(central_widget)
        
        config_group = QGroupBox("串口配置")
        config_layout = QHBoxLayout(config_group)
        
        config_layout.addWidget(QLabel("串口:"))
        self.cbo_port = QComboBox()
        self.cbo_port.setMinimumWidth(120)
        config_layout.addWidget(self.cbo_port)
        
        config_layout.addWidget(QLabel("波特率:"))
        self.cbo_baudrate = QComboBox()
        self.cbo_baudrate.addItems(['9600', '19200', '38400', '57600', '115200', '4800', '2400', '1200'])
        self.cbo_baudrate.setCurrentText('115200')
        config_layout.addWidget(self.cbo_baudrate)
        
        config_layout.addWidget(QLabel("数据位:"))
        self.cbo_databits = QComboBox()
        self.cbo_databits.addItems(['8', '7', '6', '5'])
        config_layout.addWidget(self.cbo_databits)
        
        config_layout.addWidget(QLabel("校验位:"))
        self.cbo_parity = QComboBox()
        self.cbo_parity.addItems(['无(N)', '奇(O)', '偶(E)', '标记(M)', '空格(S)'])
        config_layout.addWidget(self.cbo_parity)
        
        config_layout.addWidget(QLabel("停止位:"))
        self.cbo_stopbits = QComboBox()
        self.cbo_stopbits.addItems(['1', '1.5', '2'])
        config_layout.addWidget(self.cbo_stopbits)
        
        self.btn_open = QPushButton("打开串口")
        self.btn_open.setMinimumWidth(100)
        config_layout.addWidget(self.btn_open)
        
        config_layout.addStretch()
        main_layout.addWidget(config_group)
        
        splitter = QSplitter(Qt.Vertical)
        
        receive_group = QGroupBox("数据接收")
        receive_layout = QVBoxLayout(receive_group)
        
        receive_toolbar = QHBoxLayout()
        receive_toolbar.addWidget(QLabel("显示格式:"))
        self.chk_receive_hex = QCheckBox("十六进制")
        receive_toolbar.addWidget(self.chk_receive_hex)
        
        self.chk_timestamp = QCheckBox("显示时间戳")
        receive_toolbar.addWidget(self.chk_timestamp)
        
        self.btn_clear_receive = QPushButton("清空接收")
        receive_toolbar.addWidget(self.btn_clear_receive)
        
        receive_toolbar.addStretch()
        receive_layout.addLayout(receive_toolbar)
        
        self.txt_receive = QTextEdit()
        self.txt_receive.setReadOnly(True)
        self.txt_receive.setFont(QFont("Consolas", 10))
        receive_layout.addWidget(self.txt_receive)
        
        splitter.addWidget(receive_group)
        
        send_group = QGroupBox("数据发送")
        send_layout = QVBoxLayout(send_group)
        
        send_toolbar = QHBoxLayout()
        send_toolbar.addWidget(QLabel("发送格式:"))
        self.chk_send_hex = QCheckBox("十六进制")
        send_toolbar.addWidget(self.chk_send_hex)
        
        self.chk_auto_send = QCheckBox("自动发送")
        send_toolbar.addWidget(self.chk_auto_send)
        
        send_toolbar.addWidget(QLabel("间隔(ms):"))
        self.spin_interval = QSpinBox()
        self.spin_interval.setRange(10, 60000)
        self.spin_interval.setValue(1000)
        self.spin_interval.setSuffix(" ms")
        send_toolbar.addWidget(self.spin_interval)
        
        send_toolbar.addStretch()
        
        self.btn_send = QPushButton("发送")
        self.btn_send.setMinimumWidth(80)
        send_toolbar.addWidget(self.btn_send)
        
        self.btn_clear_send = QPushButton("清空发送")
        send_toolbar.addWidget(self.btn_clear_send)
        
        send_layout.addLayout(send_toolbar)
        
        self.txt_send = QTextEdit()
        self.txt_send.setFont(QFont("Consolas", 10))
        send_layout.addWidget(self.txt_send)
        
        splitter.addWidget(send_group)
        
        main_layout.addWidget(splitter)
        
        self.status_label = QLabel("就绪")
        self.statusBar().addWidget(self.status_label)
    
    def setup_connections(self):
        self.btn_open.clicked.connect(self.toggle_serial)
        self.btn_send.clicked.connect(self.send_data)
        self.btn_clear_receive.clicked.connect(self.clear_receive)
        self.btn_clear_send.clicked.connect(self.clear_send)
        self.chk_auto_send.stateChanged.connect(self.toggle_auto_send)
        self.spin_interval.valueChanged.connect(self.on_interval_changed)
        self.chk_receive_hex.stateChanged.connect(self.on_display_format_changed)
    
    def refresh_ports(self):
        if self.serial_thread.is_open():
            return
        
        current_ports = [self.cbo_port.itemText(i) for i in range(self.cbo_port.count())]
        available_ports = SerialPortThread.get_available_ports()
        
        port_list = [port['device'] for port in available_ports]
        
        if port_list != current_ports:
            self.cbo_port.clear()
            self.cbo_port.addItems(port_list)
    
    def get_parity_code(self):
        parity_map = {
            '无(N)': 'N',
            '奇(O)': 'O',
            '偶(E)': 'E',
            '标记(M)': 'M',
            '空格(S)': 'S'
        }
        return parity_map.get(self.cbo_parity.currentText(), 'N')
    
    def toggle_serial(self):
        if self.serial_thread.is_open():
            self.serial_thread.close_port()
            self.btn_open.setText("打开串口")
            self.set_config_enabled(True)
            self.status_label.setText("串口已关闭")
        else:
            port_name = self.cbo_port.currentText()
            if not port_name:
                QMessageBox.warning(self, "警告", "请选择串口")
                return
            
            baudrate = int(self.cbo_baudrate.currentText())
            bytesize = int(self.cbo_databits.currentText())
            parity = self.get_parity_code()
            stopbits = float(self.cbo_stopbits.currentText())
            
            self.serial_thread.set_parameters(port_name, baudrate, bytesize, parity, stopbits)
            success, message = self.serial_thread.open_port()
            
            if success:
                self.btn_open.setText("关闭串口")
                self.set_config_enabled(False)
                self.status_label.setText(f"已连接: {port_name} @ {baudrate}bps")
            else:
                QMessageBox.critical(self, "错误", message)
    
    def set_config_enabled(self, enabled):
        self.cbo_port.setEnabled(enabled)
        self.cbo_baudrate.setEnabled(enabled)
        self.cbo_databits.setEnabled(enabled)
        self.cbo_parity.setEnabled(enabled)
        self.cbo_stopbits.setEnabled(enabled)
    
    def send_data(self):
        text = self.txt_send.toPlainText().strip()
        if not text:
            return
        
        if not self.serial_thread.is_open():
            QMessageBox.warning(self, "警告", "请先打开串口")
            return
        
        try:
            if self.chk_send_hex.isChecked():
                hex_str = text.replace(' ', '')
                if len(hex_str) % 2 != 0:
                    QMessageBox.warning(self, "警告", "十六进制数据长度必须为偶数")
                    return
                data = bytes.fromhex(hex_str)
            else:
                data = text.encode('gbk')
            
            self.serial_thread.write_data(data)
        except ValueError as e:
            QMessageBox.warning(self, "警告", f"数据格式错误: {str(e)}")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"发送失败: {str(e)}")
    
    def auto_send_data(self):
        if self.serial_thread.is_open():
            self.send_data()
    
    def toggle_auto_send(self, state):
        if state == Qt.Checked:
            if not self.serial_thread.is_open():
                QMessageBox.warning(self, "警告", "请先打开串口")
                self.chk_auto_send.setChecked(False)
                return
            self.timer_sender.set_interval(self.spin_interval.value())
            self.timer_sender.start()
            self.spin_interval.setEnabled(False)
        else:
            self.timer_sender.stop()
            self.spin_interval.setEnabled(True)
    
    def on_interval_changed(self, value):
        if self.timer_sender.enabled:
            self.timer_sender.set_interval(value)
    
    def on_display_format_changed(self, state):
        if len(self.receive_buffer) > 0:
            self.refresh_display()
    
    def refresh_display(self):
        self.txt_receive.clear()
        if len(self.receive_buffer) == 0:
            return
        
        if self.chk_receive_hex.isChecked():
            display_text = self.receive_buffer.to_hex_string(' ')
        else:
            display_text = self.receive_buffer.decode_text()
        
        cursor = self.txt_receive.textCursor()
        cursor.movePosition(QTextCursor.End)
        cursor.insertText(display_text)
        self.txt_receive.setTextCursor(cursor)
        self.txt_receive.ensureCursorVisible()
    
    def on_data_received(self, data):
        try:
            self.receive_buffer.append(data)
            
            if self.chk_receive_hex.isChecked():
                display_text = ' '.join([f'{b:02X}' for b in data]) + ' '
            else:
                display_text = data.decode('gbk', errors='replace')
            
            if self.chk_timestamp.isChecked():
                timestamp = QDateTime.currentDateTime().toString("HH:mm:ss.zzz")
                display_text = f"[{timestamp}] {display_text}"
            
            cursor = self.txt_receive.textCursor()
            cursor.movePosition(QTextCursor.End)
            cursor.insertText(display_text)
            self.txt_receive.setTextCursor(cursor)
            self.txt_receive.ensureCursorVisible()
        except Exception as e:
            print(f"显示数据错误: {e}")
    
    def on_serial_error(self, error_msg):
        QMessageBox.critical(self, "串口错误", error_msg)
        if self.serial_thread.is_open():
            self.toggle_serial()
    
    def clear_receive(self):
        self.txt_receive.clear()
        self.receive_buffer.clear()
    
    def clear_send(self):
        self.txt_send.clear()
    
    def closeEvent(self, event):
        self.refresh_timer.stop()
        self.timer_sender.stop()
        self.serial_thread.close_port()
        event.accept()
