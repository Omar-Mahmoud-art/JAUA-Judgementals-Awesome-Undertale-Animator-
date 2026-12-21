# copy pasted from jarona player lol
import sys
import os
import random
import json
import re
import yt_dlp
import urllib.request
import html as htmllib
from pathlib import Path
from PyQt6 import uic
from PyQt6.QtGui import QPixmap, QStandardItem, QStandardItemModel, QPainter, QColor, QIcon, QImageReader, QAction
from PyQt6.QtCore import QUrl, QEvent, Qt, QThread, pyqtSignal, QTimer, QPoint, QPointF, QEasingCurve, QSize
from PyQt6.QtOpenGLWidgets import QOpenGLWidget
from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer, QMediaMetaData, QAudioBufferOutput
from PyQt6.QtWidgets import QApplication, QMainWindow, QPushButton, QVBoxLayout, QWidget, QFileDialog, QStyle, QGraphicsScene, QListView, QInputDialog, QMessageBox, QDialog, QHBoxLayout, QMenu

# don't mind me
CURVES = {
    "Linear": QEasingCurve.Type.Linear,
    "In Cubic": QEasingCurve.Type.InCubic,
    "Out Cubic": QEasingCurve.Type.OutCubic,
    "InOut Cubic": QEasingCurve.Type.InOutCubic,
    "Out Bounce": QEasingCurve.Type.OutBounce,
    "Out Elastic": QEasingCurve.Type.OutElastic,
}

def resource_path(relative_path: str) -> str:
    base_path = getattr(sys, "_MEIPASS", os.path.abspath("."))
    return os.path.join(base_path, relative_path)

class cache(QThread):
    pass

# i am just used to the godot methods lol
def clamp(value, min_val, max_val):
  return max(min_val, min(value, max_val))
def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t

def sprite(IMG, H, K):
    read = QImageReader(IMG)
    size = read.size()
    if size.isValid():
        h = size.height()
        w = size.width()
        FRAME_H = h//K
        FRAME_W = w//H
        return [[QPixmap(IMG).copy(x * FRAME_W, y * FRAME_H, FRAME_W, FRAME_H) for x in range(H)] for y in range(K)]
                
def editSprite(PIXMAP, H, K):
    w = PIXMAP.size().width()
    h = PIXMAP.size().height()
    frame_h = w//H
    frame_w = h//K
    return [[PIXMAP.copy(x * frame_w, y * frame_h, frame_w, frame_h) for x in range(H)] for y in range(K)]

class MAIN(QMainWindow):
    sprite_added = pyqtSignal(object)
    sprite_property_changed = pyqtSignal(int)
    def __init__(self):
        super().__init__()
        uic.loadUi(resource_path("main.ui"), self)
        self.frame = QTimer(self)
        self.STEPS = []
        self.current_sprite_idx = 0
        self.spriteObjects = []
        self.KEYBUT = []
        self.sprite_added.connect(self.NEW_SPR)
        self.sprite_property_changed.connect(self.SPRITEMOVED)
        self.CURRENT_TIME = 0
        self.PLAYING = False
        self.frame.setInterval(16)
        self.frame.timeout.connect(self.process)
        self.setAcceptDrops(True)
        self.frame.start()
        self.TIME.valueChanged.connect(self.TimeCalc)
        self.scene = QGraphicsScene(self)
        self.scene.setSceneRect(0, 0, self.SCENE.width(), self.SCENE.height())
        self.SCENE.setScene(self.scene)
        self.SCENE.setViewport(QOpenGLWidget())
        self.SCENE.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.SCENE.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.SCENE.setAcceptDrops(False)
        self.OBJmodel = QStandardItemModel()
        self.PROPmodel = QStandardItemModel()
        self.PROP.setModel(self.PROPmodel)
        self.PLAY.clicked.connect(lambda: setattr(self, 'PLAYING', not self.PLAYING))
        self.OBJECTS.setModel(self.OBJmodel)
        self.OBJmodel.itemChanged.connect(self.ITEM_CHANGED)
        self.PROPmodel.itemChanged.connect(self.PROPERTY_CHANGED)
        self.OBJECTS.selectionModel().selectionChanged.connect(self.OBJECT_CLICKED)
        self.SCENE.viewport().setAcceptDrops(False)

    def rebuild_timeline(self):
        for k in self.KEYBUT:
            k.deleteLater()
        self.KEYBUT.clear()
        if not self.spriteObjects:
            return

        keyframes = sorted(self.spriteObjects[self.current_sprite_idx][4], key=lambda kf: kf[0])
        for t, _, _ in keyframes:
            btn = QPushButton(f"{t}", self.TIMELINE)
            btn.setFixedSize(QSize(100,24))
            btn.clicked.connect(lambda _checked=False, frame=t: self.TIME.setValue(frame))
            btn.show()
            btn.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            btn.customContextMenuRequested.connect(lambda pos, b=btn, f=t: self.KEYFRAME_MENU(pos, b, f))
            val = QStyle.sliderPositionFromValue(
                self.TIME.minimum(),
                self.TIME.maximum(),
                t,
                self.TIME.width()
            )
            btn.move(QPoint(val-50, btn.pos().y()))
            self.KEYBUT.append(btn)


    
    def process(self):
        if self.PLAYING:
            self.CURRENT_TIME += 1
            self.CURRENT_TIME = clamp(self.CURRENT_TIME, 0, self.TIME.maximum())
            self.TIME.setValue(self.CURRENT_TIME)
            if self.CURRENT_TIME == self.TIME.maximum():
                self.PLAYING = False
                self.CURRENT_TIME = 0
    
    def TimeCalc(self, val):
        self.CURRENT_TIME = val

        for i, arr in enumerate(self.spriteObjects):
            prev_key = None
            next_key = None

            for t, k, c in sorted(arr[4], key=lambda key: key[0]):
                if t <= val:
                    prev_key = [t, k]
                elif next_key is None:
                    next_key = [t, k]

            if prev_key and next_key:
                curve = QEasingCurve(c)
                progress = (val - prev_key[0]) / (next_key[0] - prev_key[0])
                progress = curve.valueForProgress(progress)
                a = prev_key[1][2]
                b = next_key[1][2]
                arr[2] = QPointF(lerp(a.x(), b.x(), progress), lerp(a.y(), b.y(), progress))
            elif prev_key:
                arr[2] = QPointF(prev_key[1][2])
            elif next_key:
                arr[2] = QPointF(next_key[1][2])
            else:
                continue

            self.sprite_property_changed.emit(i)
        
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()
    def dropEvent(self, event):
        files = [
            url.toLocalFile()
            for url in event.mimeData().urls()
            if url.toLocalFile().lower().endswith((".png"))
            and os.path.isfile(url.toLocalFile())
        ]
        if files:
            for path in files:
                OBJ = sprite(path,1,1)
                view_pos = self.SCENE.viewport().mapFrom(self, event.position().toPoint())
                scene_pos = self.SCENE.mapToScene(view_pos)
                self.spriteObjects.append(["".join([x for x in Path(path).name.split(".") if x != Path(path).name.split(".")[-1]]),OBJ,scene_pos])
                self.sprite_added.emit(OBJ)
    def NEW_SPR(self, OBJ):
        I = len(self.spriteObjects)-1
        P = self.spriteObjects[I][2]
        N = self.spriteObjects[I][0]
        SPR = self.scene.addPixmap(OBJ[0][0])
        SPR.setPos(P)
        self.spriteObjects[I].append(SPR)
        self.spriteObjects[I].append([]) # for keyframes
        INDEX = 0
        ITEM = QStandardItem()
        while True:
            INDEX += 1
            if not self.OBJmodel.findItems(N):
                ITEM = QStandardItem(N)
                break
            else:
                if self.OBJmodel.findItems(N+f"({INDEX})"): continue
                ITEM = QStandardItem(N + f"({INDEX})")
                break
        ITEM.setEditable(True)
        ITEM.setData(I,Qt.ItemDataRole.UserRole)
        ITEM.setData(ITEM.text().strip(), Qt.ItemDataRole.UserRole + 1) # for reverting
        self.OBJmodel.appendRow(ITEM)
    def ITEM_CHANGED(self, sel):
        DAT = sel.text().strip()
        old_name = sel.data(Qt.ItemDataRole.UserRole + 1)
        if not DAT or len(self.OBJmodel.findItems(DAT)) > 1:
            self.OBJmodel.blockSignals(True)
            sel.setText(old_name)
            self.OBJmodel.blockSignals(False)
            if DAT:
                QMessageBox.information(
                    self,
                    "Can't rename Object",
                    "Can't rename object to that specific name (either already exists or empty)"
                )
        else:
            self.OBJmodel.blockSignals(True)
            sel.setText(DAT)
            sel.setData(DAT, Qt.ItemDataRole.UserRole + 1)
            self.OBJmodel.blockSignals(False)

    def OBJECT_CLICKED(self,sel, desel):
        DATs = sel.indexes()
        if not DATs:
            return
        DAT = DATs[0].data(Qt.ItemDataRole.UserRole)
        for i, o in enumerate(self.spriteObjects):
            if DAT == i:
                self.PROPmodel.clear()
                self.PROPmodel.setHorizontalHeaderLabels(["Property", "Value",""])
                self.current_sprite_idx = DAT
                POS = QStandardItem("Position")
                POS.setEditable(False)

                X_label = QStandardItem("X")
                X_label.setEditable(False)
                X_val = QStandardItem(str(o[2].x()))

                Y_label = QStandardItem("Y")
                Y_label.setEditable(False)
                Y_val = QStandardItem(str(o[2].y()))

                K = QStandardItem()
                K.setEditable(False)
                btn = QPushButton("KEY")
                btn.setMaximumWidth(50)
                btn.clicked.connect(self.KEYFRAME)
                POS.appendRow([X_label, X_val])
                POS.appendRow([Y_label, Y_val])
                blank = QStandardItem("")
                blank.setEditable(False)
                self.PROPmodel.appendRow([POS, blank, K])
                self.PROP.setIndexWidget(K.index(), btn)
        self.rebuild_timeline()
    def PROPERTY_CHANGED(self, item):
        parent = item.parent()
        if parent and parent.text() == "Position":
            new_val = float(item.text())
            match item.row():
                case 0:
                    self.spriteObjects[self.current_sprite_idx][2].setX(new_val)
                case 1:
                    self.spriteObjects[self.current_sprite_idx][2].setY(new_val)
            self.sprite_property_changed.emit(self.current_sprite_idx)
    def SPRITEMOVED(self, idx):
        obj = self.spriteObjects[idx][3]
        obj.setPos(self.spriteObjects[idx][2])
 
    def KEYFRAME(self):
        theKeyframed = self.spriteObjects[self.current_sprite_idx][:3]
        theKeyframed[2] = QPointF(theKeyframed[2])
        for i, K in enumerate(self.spriteObjects[self.current_sprite_idx][4]):
            if K[0] == self.CURRENT_TIME:
                self.spriteObjects[self.current_sprite_idx][4].pop(i)
        self.spriteObjects[self.current_sprite_idx][4].append([self.CURRENT_TIME, theKeyframed, QEasingCurve.Type.Linear])
        self.spriteObjects[self.current_sprite_idx][4].sort()
        self.rebuild_timeline()
    def KEYFRAME_MENU(self, pos, obj, t):
        menu = QMenu(self)

        curveO = menu.addMenu("Change Curve")
        curve_actions = {}
        for name, curve_type in CURVES.items():
            action = curveO.addAction(name)
            curve_actions[action] = curve_type

        remO = QAction("Remove", self)
        menu.addAction(remO)

        c = menu.exec(obj.mapToGlobal(pos))
        if c == remO:
            self.spriteObjects[self.current_sprite_idx][4] = [k for k in self.spriteObjects[self.current_sprite_idx][4] if k[0] != t]
            self.rebuild_timeline()
            self.TimeCalc(self.CURRENT_TIME)
        elif c in curve_actions:
            for i, F in enumerate(self.spriteObjects[self.current_sprite_idx][4]):
                if F[0] == t:
                    self.spriteObjects[self.current_sprite_idx][4][i][2] = curve_actions[c]
                    self.TimeCalc(self.CURRENT_TIME)




app = QApplication(sys.argv)
window = MAIN()
window.show()
sys.exit(app.exec())
