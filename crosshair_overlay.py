import sys
import json
import os
from dataclasses import dataclass
from typing import Optional
import threading
import signal

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QSlider, QPushButton, QColorDialog, QDoubleSpinBox,
    QGroupBox, QGridLayout, QMessageBox, QSystemTrayIcon, QMenu,
    QStyle, QCheckBox
)
from PyQt5.QtCore import (
    Qt, QTimer, QPoint, QRect, pyqtSignal, QSettings,
    QPropertyAnimation, QEasingCurve, QObject
)
from PyQt5.QtGui import (
    QPainter, QPen, QColor, QBrush, QFont, QIcon,
    QPixmap, QPainterPath
)

# Добавляем библиотеку для горячих клавиш
try:
    import keyboard
    KEYBOARD_AVAILABLE = True
except ImportError:
    KEYBOARD_AVAILABLE = False
    print("Warning: keyboard library not installed. Hotkeys disabled.")

# Конфигурация
CONFIG_FILE = "crosshair_config.json"
SETTINGS_FILE = "crosshair_settings.ini"

@dataclass
class CrosshairConfig:
    """Конфигурация прицела"""
    color: tuple = (0, 255, 0)  # RGB
    length: float = 20.0  # длина линий в пикселях
    thickness: float = 2.0  # толщина линий
    gap: float = 8.0  # внутренний зазор
    opacity: float = 1.0  # прозрачность (0.0 - 1.0)
    show_dot: bool = False  # показывать точку в центре
    dot_size: float = 3.0  # размер центральной точки

class HotkeySignals(QObject):
    """Сигналы для горячих клавиш"""
    force_quit_signal = pyqtSignal()

class HotkeyManager:
    """Менеджер горячих клавиш"""
    
    def __init__(self, app_instance):
        self.app = app_instance
        self.hotkey = "ctrl+alt+p"
        self.is_registered = False
        self.signals = HotkeySignals()
        self.should_stop = False
        
        # Подключаем сигнал к методу выхода
        self.signals.force_quit_signal.connect(self.app.exit_app)
        
    def register_hotkey(self):
        """Регистрация горячей клавиши"""
        if KEYBOARD_AVAILABLE:
            try:
                # Запускаем в отдельном потоке
                self.hotkey_thread = threading.Thread(target=self._hotkey_listener, daemon=True)
                self.hotkey_thread.start()
                self.is_registered = True
                print(f"Горячая клавиша {self.hotkey.upper()} зарегистрирована")
            except Exception as e:
                print(f"Ошибка регистрации горячей клавиши: {e}")
        else:
            print("Библиотека keyboard не установлена. Горячие клавиши отключены.")
    
    def _hotkey_listener(self):
        """Слушатель горячих клавиш в отдельном потоке"""
        try:
            # Используем wait() вместо add_hotkey для надежности
            keyboard.add_hotkey(self.hotkey, self._on_hotkey_pressed)
            
            # Держим поток активным
            while not self.should_stop:
                keyboard.wait()
                
        except Exception as e:
            print(f"Ошибка в слушателе горячих клавиш: {e}")
    
    def _on_hotkey_pressed(self):
        """Обработчик нажатия горячей клавиши"""
        print(f"Горячая клавиша {self.hotkey.upper()} нажата. Завершение программы...")
        
        # Способ 1: Через сигнал Qt (основной)
        self.signals.force_quit_signal.emit()
        
        # Способ 2: Таймер Qt (запасной)
        QTimer.singleShot(100, self._force_quit_backup)
        
        # Способ 3: Прямое завершение процесса (если другие не сработали)
        threading.Timer(2.0, self._force_quit_emergency).start()
    
    def _force_quit_backup(self):
        """Запасной метод выхода через таймер"""
        try:
            if self.app and hasattr(self.app, 'exit_app'):
                self.app.exit_app()
        except:
            pass
    
    def _force_quit_emergency(self):
        """Экстренное завершение процесса"""
        print("Экстренное завершение процесса...")
        os._exit(0)
    
    def unregister_hotkey(self):
        """Отмена регистрации горячей клавиши"""
        self.should_stop = True
        if KEYBOARD_AVAILABLE and self.is_registered:
            try:
                keyboard.remove_hotkey(self.hotkey)
                keyboard.unhook_all()
                self.is_registered = False
            except:
                pass

class CrosshairOverlay(QMainWindow):
    """Основное окно прицела"""
    
    def __init__(self):
        super().__init__()
        self.config = self.load_config()
        self.init_ui()
        self.setup_window_properties()
        self.update_crosshair()
        
    def init_ui(self):
        """Инициализация UI"""
        self.setWindowTitle("Crosshair Overlay")
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)  # Ключевое свойство!
        self.setWindowFlags(
            Qt.FramelessWindowHint |
            Qt.WindowStaysOnTopHint |
            Qt.Tool |
            Qt.NoDropShadowWindowHint |
            Qt.WindowTransparentForInput
        )
        
        # Создаем центральный виджет
        central_widget = QWidget()
        central_widget.setAttribute(Qt.WA_TranslucentBackground)
        central_widget.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setCentralWidget(central_widget)
        
        # Устанавливаем размер на весь экран
        self.set_screen_size()
        
        # Таймер для отслеживания изменений режима отображения
        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self.check_display_changes)
        self.update_timer.start(100)  # Проверка каждые 100 мс
        
    def setup_window_properties(self):
        """Настройка свойств окна для работы с играми"""
        # Windows-specific: делаем окно click-through
        if sys.platform == 'win32':
            import ctypes
            from ctypes import wintypes
            
            # Константы для Windows API
            WS_EX_LAYERED = 0x80000
            WS_EX_TRANSPARENT = 0x20
            WS_EX_TOOLWINDOW = 0x80
            WS_EX_NOACTIVATE = 0x08000000
            
            hwnd = int(self.winId())
            
            # Устанавливаем расширенные стили окна
            ctypes.windll.user32.SetWindowLongW(
                hwnd, 
                -20,  # GWL_EXSTYLE
                WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
            )
            
            # Делаем окно всегда поверх всех
            ctypes.windll.user32.SetWindowPos(
                hwnd, 
                -1,  # HWND_TOPMOST
                0, 0, 0, 0,
                0x0002 | 0x0001  # SWP_NOMOVE | SWP_NOSIZE
            )
    
    def set_screen_size(self):
        """Установка размера окна на весь экран"""
        screen = QApplication.primaryScreen()
        if screen:
            geometry = screen.geometry()
            self.setGeometry(geometry)
            self.centralWidget().setGeometry(0, 0, geometry.width(), geometry.height())
    
    def check_display_changes(self):
        """Проверка изменений режима отображения"""
        screen = QApplication.primaryScreen()
        if screen and self.geometry() != screen.geometry():
            self.set_screen_size()
            self.update()
    
    def paintEvent(self, event):
        """Отрисовка прицела"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        # Настройка пера
        color = QColor(*self.config.color)
        color.setAlphaF(self.config.opacity)
        pen = QPen(color, self.config.thickness, Qt.SolidLine, Qt.RoundCap)
        painter.setPen(pen)
        
        # Получаем центр экрана (целые числа)
        center_x = self.width() // 2
        center_y = self.height() // 2
        
        # Преобразуем дробные значения в целые для отрисовки
        gap = int(round(self.config.gap))
        length = int(round(self.config.length))
        
        # Рисуем линии прицела
        # Верхняя линия
        painter.drawLine(
            center_x, 
            center_y - gap,
            center_x, 
            center_y - gap - length
        )
        
        # Нижняя линия
        painter.drawLine(
            center_x, 
            center_y + gap,
            center_x, 
            center_y + gap + length
        )
        
        # Левая линия
        painter.drawLine(
            center_x - gap,
            center_y,
            center_x - gap - length,
            center_y
        )
        
        # Правая линия
        painter.drawLine(
            center_x + gap,
            center_y,
            center_x + gap + length,
            center_y
        )
        
        # Рисуем центральную точку если нужно
        if self.config.show_dot:
            painter.setBrush(QBrush(color))
            painter.setPen(Qt.NoPen)
            dot_size = int(round(self.config.dot_size))
            painter.drawEllipse(
                QPoint(center_x, center_y),
                dot_size,
                dot_size
            )
    
    def update_crosshair(self):
        """Обновление отображения прицела"""
        self.update()
        self.save_config()
    
    def load_config(self) -> CrosshairConfig:
        """Загрузка конфигурации из файла"""
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r') as f:
                    data = json.load(f)
                    return CrosshairConfig(
                        color=tuple(data.get('color', [0, 255, 0])),
                        length=data.get('length', 20.0),
                        thickness=data.get('thickness', 2.0),
                        gap=data.get('gap', 8.0),
                        opacity=data.get('opacity', 1.0),
                        show_dot=data.get('show_dot', False),
                        dot_size=data.get('dot_size', 3.0)
                    )
            except:
                pass
        return CrosshairConfig()
    
    def save_config(self):
        """Сохранение конфигурации в файл"""
        data = {
            'color': list(self.config.color),
            'length': self.config.length,
            'thickness': self.config.thickness,
            'gap': self.config.gap,
            'opacity': self.config.opacity,
            'show_dot': self.config.show_dot,
            'dot_size': self.config.dot_size
        }
        with open(CONFIG_FILE, 'w') as f:
            json.dump(data, f, indent=2)
    
    def closeEvent(self, event):
        """Обработка закрытия окна"""
        print("Закрытие прицела...")
        self.save_config()
        event.accept()

class SettingsWindow(QWidget):
    """Окно настроек прицела"""
    
    config_changed = pyqtSignal()
    
    def __init__(self, config: CrosshairConfig, parent=None):
        super().__init__(parent)
        self.config = config
        self.init_ui()
        
    def init_ui(self):
        """Инициализация UI настроек"""
        self.setWindowTitle("Настройки прицела")
        self.setWindowFlags(
            Qt.Window |
            Qt.WindowStaysOnTopHint |
            Qt.CustomizeWindowHint |
            Qt.WindowTitleHint |
            Qt.WindowCloseButtonHint
        )
        self.setFixedSize(450, 550)
        
        layout = QVBoxLayout()
        
        # Группа настроек внешнего вида
        appearance_group = QGroupBox("Внешний вид")
        appearance_layout = QGridLayout()
        
        # Цвет
        appearance_layout.addWidget(QLabel("Цвет:"), 0, 0)
        self.color_button = QPushButton()
        self.update_color_button()
        self.color_button.clicked.connect(self.choose_color)
        appearance_layout.addWidget(self.color_button, 0, 1)
        
        # Длина линий
        appearance_layout.addWidget(QLabel("Длина линий:"), 1, 0)
        self.length_slider = QSlider(Qt.Horizontal)
        self.length_slider.setRange(5, 100)
        self.length_slider.setValue(int(self.config.length))
        self.length_slider.valueChanged.connect(self.update_length)
        appearance_layout.addWidget(self.length_slider, 1, 1)
        
        self.length_spin = QDoubleSpinBox()
        self.length_spin.setRange(5.0, 100.0)
        self.length_spin.setSingleStep(0.5)
        self.length_spin.setValue(self.config.length)
        self.length_spin.valueChanged.connect(self.update_length_spin)
        appearance_layout.addWidget(self.length_spin, 1, 2)
        
        # Толщина линий
        appearance_layout.addWidget(QLabel("Толщина линий:"), 2, 0)
        self.thickness_slider = QSlider(Qt.Horizontal)
        self.thickness_slider.setRange(1, 20)
        self.thickness_slider.setValue(int(self.config.thickness * 10))
        self.thickness_slider.valueChanged.connect(self.update_thickness)
        appearance_layout.addWidget(self.thickness_slider, 2, 1)
        
        self.thickness_spin = QDoubleSpinBox()
        self.thickness_spin.setRange(0.5, 20.0)
        self.thickness_spin.setSingleStep(0.5)
        self.thickness_spin.setValue(self.config.thickness)
        self.thickness_spin.valueChanged.connect(self.update_thickness_spin)
        appearance_layout.addWidget(self.thickness_spin, 2, 2)
        
        # Внутренний зазор
        appearance_layout.addWidget(QLabel("Внутренний зазор:"), 3, 0)
        self.gap_slider = QSlider(Qt.Horizontal)
        self.gap_slider.setRange(0, 40)
        self.gap_slider.setValue(int(self.config.gap * 2))
        self.gap_slider.valueChanged.connect(self.update_gap)
        appearance_layout.addWidget(self.gap_slider, 3, 1)
        
        self.gap_spin = QDoubleSpinBox()
        self.gap_spin.setRange(0.0, 20.0)
        self.gap_spin.setSingleStep(0.5)
        self.gap_spin.setValue(self.config.gap)
        self.gap_spin.valueChanged.connect(self.update_gap_spin)
        appearance_layout.addWidget(self.gap_spin, 3, 2)
        
        # Прозрачность
        appearance_layout.addWidget(QLabel("Прозрачность:"), 4, 0)
        self.opacity_slider = QSlider(Qt.Horizontal)
        self.opacity_slider.setRange(10, 100)
        self.opacity_slider.setValue(int(self.config.opacity * 100))
        self.opacity_slider.valueChanged.connect(self.update_opacity)
        appearance_layout.addWidget(self.opacity_slider, 4, 1)
        
        self.opacity_label = QLabel(f"{int(self.config.opacity * 100)}%")
        appearance_layout.addWidget(self.opacity_label, 4, 2)
        
        appearance_group.setLayout(appearance_layout)
        layout.addWidget(appearance_group)
        
        # Группа дополнительных настроек
        extra_group = QGroupBox("Дополнительно")
        extra_layout = QVBoxLayout()
        
        # Центральная точка
        self.show_dot_check = QCheckBox("Показывать центральную точку")
        self.show_dot_check.setChecked(self.config.show_dot)
        self.show_dot_check.stateChanged.connect(self.update_show_dot)
        extra_layout.addWidget(self.show_dot_check)
        
        # Размер точки
        dot_layout = QHBoxLayout()
        dot_layout.addWidget(QLabel("Размер точки:"))
        self.dot_size_slider = QSlider(Qt.Horizontal)
        self.dot_size_slider.setRange(1, 20)
        self.dot_size_slider.setValue(int(self.config.dot_size * 10))
        self.dot_size_slider.valueChanged.connect(self.update_dot_size)
        dot_layout.addWidget(self.dot_size_slider)
        
        self.dot_size_spin = QDoubleSpinBox()
        self.dot_size_spin.setRange(0.5, 20.0)
        self.dot_size_spin.setSingleStep(0.5)
        self.dot_size_spin.setValue(self.config.dot_size)
        self.dot_size_spin.valueChanged.connect(self.update_dot_size_spin)
        dot_layout.addWidget(self.dot_size_spin)
        
        extra_layout.addLayout(dot_layout)
        extra_group.setLayout(extra_layout)
        layout.addWidget(extra_group)
        
        # Кнопки управления
        button_layout = QHBoxLayout()
        
        self.save_button = QPushButton("Сохранить")
        self.save_button.clicked.connect(self.save_settings)
        button_layout.addWidget(self.save_button)
        
        self.reset_button = QPushButton("Сбросить")
        self.reset_button.clicked.connect(self.reset_settings)
        button_layout.addWidget(self.reset_button)
        
        layout.addLayout(button_layout)
        
        # Информация о горячих клавишах
        hotkey_info = QLabel(
            "ГОРЯЧИЕ КЛАВИШИ:\n"
            "Ctrl+Alt+P - принудительное завершение программы\n"
            "(если не сработает - нажмите несколько раз)"
        )
        hotkey_info.setWordWrap(True)
        hotkey_info.setStyleSheet("color: #FF6600; font-size: 11px; font-weight: bold; margin-top: 10px;")
        layout.addWidget(hotkey_info)
        
        # Информация
        info_label = QLabel(
            "Прицел не блокирует клики мыши.\n"
            "Работает поверх всех окон и игр.\n"
            "Для выхода используйте трей или Ctrl+Alt+P."
        )
        info_label.setWordWrap(True)
        info_label.setStyleSheet("color: gray; font-size: 10px;")
        layout.addWidget(info_label)
        
        self.setLayout(layout)
        
        # Загружаем позицию окна
        settings = QSettings(SETTINGS_FILE, QSettings.IniFormat)
        pos = settings.value("settings_window_pos")
        if pos:
            self.move(pos)
    
    def update_color_button(self):
        """Обновление кнопки выбора цвета"""
        color = QColor(*self.config.color)
        self.color_button.setStyleSheet(
            f"background-color: {color.name()}; "
            f"border: 1px solid black; "
            f"min-height: 30px;"
        )
        self.color_button.setText(color.name().upper())
    
    def choose_color(self):
        """Выбор цвета"""
        color = QColorDialog.getColor(QColor(*self.config.color), self)
        if color.isValid():
            self.config.color = (color.red(), color.green(), color.blue())
            self.update_color_button()
            self.config_changed.emit()
    
    def update_length(self, value):
        """Обновление длины линий"""
        self.config.length = float(value)
        self.length_spin.setValue(self.config.length)
        self.config_changed.emit()
    
    def update_length_spin(self, value):
        """Обновление длины линий через спинбокс"""
        self.config.length = value
        self.length_slider.setValue(int(value))
        self.config_changed.emit()
    
    def update_thickness(self, value):
        """Обновление толщины линий"""
        self.config.thickness = value / 10.0
        self.thickness_spin.setValue(self.config.thickness)
        self.config_changed.emit()
    
    def update_thickness_spin(self, value):
        """Обновление толщины линий через спинбокс"""
        self.config.thickness = value
        self.thickness_slider.setValue(int(value * 10))
        self.config_changed.emit()
    
    def update_gap(self, value):
        """Обновление зазора"""
        self.config.gap = value / 2.0
        self.gap_spin.setValue(self.config.gap)
        self.config_changed.emit()
    
    def update_gap_spin(self, value):
        """Обновление зазора через спинбокс"""
        self.config.gap = value
        self.gap_slider.setValue(int(value * 2))
        self.config_changed.emit()
    
    def update_opacity(self, value):
        """Обновление прозрачности"""
        self.config.opacity = value / 100.0
        self.opacity_label.setText(f"{value}%")
        self.config_changed.emit()
    
    def update_show_dot(self, state):
        """Обновление отображения точки"""
        self.config.show_dot = bool(state)
        self.config_changed.emit()
    
    def update_dot_size(self, value):
        """Обновление размера точки"""
        self.config.dot_size = value / 10.0
        self.dot_size_spin.setValue(self.config.dot_size)
        self.config_changed.emit()
    
    def update_dot_size_spin(self, value):
        """Обновление размера точки через спинбокс"""
        self.config.dot_size = value
        self.dot_size_slider.setValue(int(value * 10))
        self.config_changed.emit()
    
    def save_settings(self):
        """Сохранение настроек"""
        self.config_changed.emit()
        QMessageBox.information(self, "Сохранено", "Настройки сохранены")
    
    def reset_settings(self):
        """Сброс настроек к значениям по умолчанию"""
        self.config = CrosshairConfig()
        self.update_color_button()
        self.length_slider.setValue(int(self.config.length))
        self.thickness_slider.setValue(int(self.config.thickness * 10))
        self.gap_slider.setValue(int(self.config.gap * 2))
        self.opacity_slider.setValue(int(self.config.opacity * 100))
        self.show_dot_check.setChecked(self.config.show_dot)
        self.dot_size_slider.setValue(int(self.config.dot_size * 10))
        self.config_changed.emit()
    
    def closeEvent(self, event):
        """Сохранение позиции окна при закрытии"""
        settings = QSettings(SETTINGS_FILE, QSettings.IniFormat)
        settings.setValue("settings_window_pos", self.pos())
        event.accept()

class Application:
    """Главный класс приложения"""
    
    def __init__(self):
        self.app = QApplication(sys.argv)
        self.app.setQuitOnLastWindowClosed(False)
        
        # Создаем менеджер горячих клавиш
        self.hotkey_manager = HotkeyManager(self)
        
        # Создаем прицел
        self.overlay = CrosshairOverlay()
        
        # Создаем окно настроек
        self.settings_window = SettingsWindow(self.overlay.config)
        self.settings_window.config_changed.connect(self.overlay.update_crosshair)
        
        # Настройка трея
        self.setup_tray()
        
        # Регистрируем горячую клавишу
        self.hotkey_manager.register_hotkey()
        
        # Показываем прицел
        self.overlay.show()
        
        # Показываем уведомление о горячей клавише
        self.show_startup_notification()
        
    def show_startup_notification(self):
        """Показ уведомления о запуске"""
        if self.tray_icon:
            self.tray_icon.showMessage(
                "Crosshair Overlay",
                "Прицел запущен\nCtrl+Alt+P - выход из программы",
                QSystemTrayIcon.Information,
                3000
            )
        
    def setup_tray(self):
        """Настройка иконки в трее"""
        self.tray_icon = QSystemTrayIcon(self.app)
        
        # Создаем иконку
        icon_pixmap = QPixmap(64, 64)
        icon_pixmap.fill(Qt.transparent)
        painter = QPainter(icon_pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(Qt.green, 4))
        painter.drawLine(32, 20, 32, 44)
        painter.drawLine(20, 32, 44, 32)
        painter.end()
        self.tray_icon.setIcon(QIcon(icon_pixmap))
        
        # Создаем меню
        tray_menu = QMenu()
        
        settings_action = tray_menu.addAction("Настройки")
        settings_action.triggered.connect(self.show_settings)
        
        tray_menu.addSeparator()
        
        # Добавляем информацию о горячей клавише в меню
        hotkey_info = tray_menu.addAction("Ctrl+Alt+P - Выход")
        hotkey_info.setEnabled(False)
        
        tray_menu.addSeparator()
        
        exit_action = tray_menu.addAction("Выход")
        exit_action.triggered.connect(self.exit_app)
        
        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.show()
        
        # Двойной клик открывает настройки
        self.tray_icon.activated.connect(self.tray_activated)
    
    def show_settings(self):
        """Показать окно настроек"""
        self.settings_window.show()
        self.settings_window.raise_()
        self.settings_window.activateWindow()
    
    def tray_activated(self, reason):
        """Обработка активации иконки в трее"""
        if reason == QSystemTrayIcon.DoubleClick:
            self.show_settings()
    
    def exit_app(self):
        """Выход из приложения"""
        print("Выполнение выхода из приложения...")
        
        # Отменяем регистрацию горячей клавиши
        self.hotkey_manager.unregister_hotkey()
        
        # Сохраняем настройки
        try:
            self.overlay.save_config()
        except:
            pass
        
        # Закрываем окна
        try:
            self.overlay.close()
        except:
            pass
            
        try:
            self.settings_window.close()
        except:
            pass
        
        # Завершаем приложение
        print("Завершение QApplication...")
        self.app.quit()
        
        # Принудительное завершение если quit() не сработал
        QTimer.singleShot(1000, self._force_exit)
    
    def _force_exit(self):
        """Принудительный выход если обычный не сработал"""
        print("Принудительное завершение процесса...")
        os._exit(0)
    
    def run(self):
        """Запуск приложения"""
        return self.app.exec_()

def main():
    """Точка входа"""
    # Обработка сигнала прерывания
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    
    app = Application()
    sys.exit(app.run())

if __name__ == "__main__":
    main()