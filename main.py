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
from PyQt6.QtGui import QPixmap, QStandardItem, QStandardItemModel, QPainter, QColor, QIcon, QImageReader, QAction, QCursor
from PyQt6.QtCore import QUrl, QEvent, Qt, QThread, pyqtSignal, QTimer, QPoint, QPointF, QEasingCurve, QSize
from PyQt6.QtOpenGLWidgets import QOpenGLWidget
from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer, QMediaMetaData, QAudioBufferOutput
from PyQt6.QtWidgets import QApplication, QMainWindow, QPushButton, QVBoxLayout, QWidget, QFileDialog, QStyle, QGraphicsScene, QListView, QInputDialog, QMessageBox, QDialog, QHBoxLayout, QMenu, QSlider, QAbstractItemView

# don't mind me
CURVES = {
    "Linear": QEasingCurve.Type.Linear,
    "In": QEasingCurve.Type.InCubic,
    "Out": QEasingCurve.Type.OutCubic,
    "InOut": QEasingCurve.Type.InOutCubic,
    "Bounce": QEasingCurve.Type.OutBounce,
    "Elastic": QEasingCurve.Type.OutElastic,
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
    reader = QImageReader(IMG)
    size = reader.size()
    if not size.isValid() or H <= 0 or K <= 0:
        return []
    pixmap = QPixmap(IMG)
    frame_w = size.width() // H
    frame_h = size.height() // K
    return [
        [pixmap.copy(x * frame_w, y * frame_h, frame_w, frame_h) for x in range(H)]
        for y in range(K)
    ]

def editSprite(PIXMAP, H, K):
    w = PIXMAP.size().width()
    h = PIXMAP.size().height()
    frame_w = w//H
    frame_h = h//K
    return [[PIXMAP.copy(x * frame_w, y * frame_h, frame_w, frame_h) for x in range(H)] for y in range(K)]

class MAIN(QMainWindow):
    sprite_added = pyqtSignal(object, str)
    sprite_property_changed = pyqtSignal(int)
    def __init__(self):
        super().__init__()
        uic.loadUi(resource_path("main.ui"), self)
        self.frame = QTimer(self)
        self.STEPS = []
        self.current_sprite_idx = 0
        self.spriteObjects = []
        self.objecthiarchy = {} # so i still have no idea how to do this but my idea is to have a sorta prent children system like in godot. it will save the parent index as the key and the children index as the values (in an array)
        # I also had the idea to sort them not based on count but based on layers so the first would be the higher in layer and under it would be the lower layers
        # altho now that i am thinking about it this will stop me form being able to make children of children but i don care :tounge-out:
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
        self.OBJECTS.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.OBJECTS.customContextMenuRequested.connect(lambda pos: self.OBJECT_MENU(pos))
        self.PROP.setModel(self.PROPmodel)
        def playclicked():
            if self.TIME.value() == self.TIME.maximum():
                self.TIME.setValue(0)
                self.CURRENT_TIME = 0
            self.PLAYING = not self.PLAYING
        self.PLAY.clicked.connect(playclicked)
        self.OBJECTS.setModel(self.OBJmodel)
        self.OBJmodel.itemChanged.connect(self.ITEM_CHANGED)
        self.PROPmodel.itemChanged.connect(self.PROPERTY_CHANGED)
        self.OBJECTS.selectionModel().selectionChanged.connect(self.OBJECT_CLICKED)
        self.OBJECTS.setDragEnabled(True)
        self.OBJECTS.setAcceptDrops(True)
        self.OBJECTS.setDropIndicatorShown(True)
        self.OBJECTS.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.OBJECTS.viewport().installEventFilter(self)
        self.SCENE.viewport().setAcceptDrops(False)

    def rebuild_timeline(self):
        for k in self.KEYBUT:
            k.deleteLater()
        self.KEYBUT.clear()
        if not self.spriteObjects:
            return

        keyframes = sorted(self.spriteObjects[self.current_sprite_idx][5], key=lambda kf: kf[0])
        for kf in keyframes:
            btn = QPushButton(f"{kf[0]}", self.TIMELINE)
            btn.setFixedSize(QSize(100, 24))
            hold = QTimer(btn)

            hold.timeout.connect(lambda b=btn, h=hold, k=kf: self.HOLDTIME(b, h, k))
            btn.pressed.connect(lambda h=hold, k=kf: (self.TIME.setValue(k[0]), h.start(500)))
            btn.released.connect(lambda h=hold: self.RELEASE(h))

            btn.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            btn.customContextMenuRequested.connect(lambda pos, b=btn, k=kf: self.KEYFRAME_MENU(pos, b, k[0]))

            val = QStyle.sliderPositionFromValue(self.TIME.minimum(), self.TIME.maximum(), kf[0], self.TIME.width())
            btn.move(val - 50, 0)
            btn.show()
            self.KEYBUT.append(btn)

    def rebuild_objecttree(self):
        self.OBJmodel.clear()
        Ac = {
            ci
            for c in self.objecthiarchy.values() 
            for ci in c
        }
    
        I = {}
        U = set()

        for i, dat in enumerate(self.spriteObjects):
            base_name = dat[0]
            name = base_name
            index = 1
        
            while name in U:
                name = f"{base_name}({index})"
                index += 1
            U.add(name)

            item = QStandardItem(name)
            item.setEditable(True)
            item.setData(i, Qt.ItemDataRole.UserRole)
            item.setData(name.strip(), Qt.ItemDataRole.UserRole + 1)
        
            I[i] = item

        for parent_id, child_ids in self.objecthiarchy.items():
            parent_item = I.get(parent_id)
            if parent_item:
                for child_id in child_ids:
                    child_item = I.get(child_id)
                    if child_item:
                        parent_item.appendRow(child_item)

        for obj_id, item in I.items():
            if obj_id not in Ac:
                self.OBJmodel.appendRow(item)

    def process(self):
        if self.PLAYING:
            self.CURRENT_TIME += 1
            self.CURRENT_TIME = clamp(self.CURRENT_TIME, 0, self.TIME.maximum())
            self.TIME.setValue(self.CURRENT_TIME)
            if self.CURRENT_TIME == self.TIME.maximum():
                self.PLAYING = False
    
    def TimeCalc(self, val):
        self.CURRENT_TIME = val
        for i, arr in enumerate(self.spriteObjects):
            prev_key = next_key = None
            for key in sorted(arr[5], key=lambda k: k[0]):
                if key[0] <= val:
                    prev_key = key
                else:
                    next_key = key
                    break

            if prev_key and next_key:
                t0, d0, curve = prev_key
                t1, d1, _ = next_key
                p = QEasingCurve(curve).valueForProgress((val - t0) / (t1 - t0))
                a, b = d0[2], d1[2]
                arr[3] = QPointF(lerp(a.x(), b.x(), p), lerp(a.y(), b.y(), p))
            elif prev_key or next_key:
                arr[3] = QPointF((prev_key or next_key)[1][2])
            else:
                continue
            arr[1] = (prev_key or next_key)[1][1]
            arr[6] = list((prev_key or next_key)[1][4])
            arr[8] = (prev_key or next_key)[1][5]
            self.drawing_reorder()
            self.showframe(arr)
            self.sprite_property_changed.emit(i)
        self.sync_props()
        
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()
    
    def dropEvent(self, event):
        files = [
            url.toLocalFile()
            for url in event.mimeData().urls()
            if url.toLocalFile().lower().endswith((".png",".jpg",".webp",".jpeg"))
            and os.path.isfile(url.toLocalFile())
        ]
        if files:
            for path in files:
                OBJ = sprite(path,1,1)
                view_pos = self.SCENE.viewport().mapFrom(self, event.position().toPoint())
                scene_pos = self.SCENE.mapToScene(view_pos)
                self.spriteObjects.append(["".join([x for x in Path(path).name.split(".") if x != Path(path).name.split(".")[-1]]),OBJ, QPixmap(path), scene_pos])
                self.sprite_added.emit(OBJ, path)

    def eventFilter(self, obj, event):
        if obj == self.OBJECTS.viewport() and event.type() == QEvent.Type.Drop:
            I = self.OBJECTS.currentIndex().data(Qt.ItemDataRole.UserRole)
            X = self.OBJECTS.indexAt(event.position().toPoint()).data(Qt.ItemDataRole.UserRole) if self.OBJECTS.indexAt(event.position().toPoint()).isValid() else -1
            event.setDropAction(Qt.DropAction.IgnoreAction)
            event.accept()
            QTimer.singleShot(0, lambda: self.set_parent(I, X))
            return True
        return super().eventFilter(obj, event)


    
    def NEW_SPR(self, OBJ, path):
        I = len(self.spriteObjects)-1
        P = self.spriteObjects[I][3]
        SPR = self.scene.addPixmap(OBJ[0][0])
        SPR.setPos(P)
        self.spriteObjects[I].append(SPR)
        self.spriteObjects[I].append([]) # for keyframes
        self.spriteObjects[I].append([0, 0]) # for frame position (shoulda done that since the beginning)
        self.spriteObjects[I].append(path) # for saving (when i do it)
        self.spriteObjects[I].append(0) # for Z index and layers (i wanted to make it a property) # i bought a proerty in egypt-
        self.objecthiarchy[I] = []
        self.rebuild_objecttree()
    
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
            self.spriteObjects[sel.data(Qt.ItemDataRole.UserRole)][0] = DAT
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

                FRAM = QStandardItem("Animation")
                FRAM.setEditable(False)

                H_label = QStandardItem("H")
                H_label.setEditable(False)
                H = QStandardItem(str(len(o[1][0])))
                K_label = QStandardItem("K")
                K_label.setEditable(False)
                k = QStandardItem(str(len(o[1])))
                fc_label = QStandardItem("Frame Count")
                fc_label.setEditable(False)
                fcX = QStandardItem(str(o[6][0]))
                fcY = QStandardItem(str(o[6][1]))
                X_label = QStandardItem("X")
                X_label.setEditable(False)
                X_val = QStandardItem(str(o[3].x()))

                Y_label = QStandardItem("Y")
                Y_label.setEditable(False)
                Y_val = QStandardItem(str(o[3].y()))

                Z_label = QStandardItem("Z index")
                Z_label.setEditable(False)
                Z = QStandardItem(str(o[8]))

                K = QStandardItem()
                K.setEditable(False)
                btn = QPushButton("KEY")
                btn.setMaximumWidth(50)
                btn.clicked.connect(self.KEYFRAME)
                POS.appendRow([X_label, X_val])
                POS.appendRow([Y_label, Y_val])
                FRAM.appendRow([H_label, H])
                FRAM.appendRow([K_label, k])
                FRAM.appendRow([fc_label, fcX, fcY])
                blank = QStandardItem("")
                blank.setEditable(False)
                self.PROPmodel.appendRow([POS, blank, K])
                self.PROPmodel.appendRow([FRAM, blank.clone(), blank.clone()]) # so i was wondering why i can edit the spaces even tho they are blank then i realized that qt doesn't let you add the same item twice
                self.PROPmodel.appendRow([Z_label, Z, blank.clone()])
                self.PROP.setIndexWidget(K.index(), btn)
        self.rebuild_timeline()
    
    def PROPERTY_CHANGED(self, item):
        parent = item.parent()
        if not parent:
            if item.column() == 1 and item.row() == 2:
                self.spriteObjects[self.current_sprite_idx][8] = int(item.text())
                self.drawing_reorder()
            return
        obj = self.spriteObjects[self.current_sprite_idx]
        try:
            val = float(item.text())
        except ValueError:
            return

        if parent.text() == "Position":
            if item.row() == 0:
                obj[3].setX(val)
            else:
                obj[3].setY(val)
            self.sprite_property_changed.emit(self.current_sprite_idx)
        elif parent.text() == "Animation":
            if val < 0 or not val.is_integer():
                return
            n = int(val)
            rows, cols = len(obj[1]), len(obj[1][0])
            if item.row() in (0, 1):
                if item.row() == 0:
                    cols = n
                else:
                    rows = n
                if not (1 <= cols <= obj[2].width() and 1 <= rows <= obj[2].height()):
                    return
                obj[1] = editSprite(obj[2], cols, rows)
            else:
                obj[6][item.column() - 1] = n
            self.showframe(obj)
            self.sync_props()
    
    def SPRITEMOVED(self, idx):
        obj = self.spriteObjects[idx][4]
        obj.setPos(self.spriteObjects[idx][3])
 
    def KEYFRAME(self):
        theKeyframed = self.spriteObjects[self.current_sprite_idx][:4]
        theKeyframed[2] = QPointF(theKeyframed[3])
        theKeyframed.append(list(self.spriteObjects[self.current_sprite_idx][6]))
        theKeyframed.append(self.spriteObjects[self.current_sprite_idx][8])
        curve = QEasingCurve.Type.Linear
        for i, K in enumerate(self.spriteObjects[self.current_sprite_idx][5]):
            if K[0] == self.CURRENT_TIME:
                curve = self.spriteObjects[self.current_sprite_idx][5][i][2]
                self.spriteObjects[self.current_sprite_idx][5].pop(i)
        self.spriteObjects[self.current_sprite_idx][5].append([self.CURRENT_TIME, theKeyframed, curve])
        self.spriteObjects[self.current_sprite_idx][5].sort()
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
            self.spriteObjects[self.current_sprite_idx][5] = [k for k in self.spriteObjects[self.current_sprite_idx][5] if k[0] != t]
            self.rebuild_timeline()
            self.TimeCalc(self.CURRENT_TIME)
        elif c in curve_actions:
            for i, F in enumerate(self.spriteObjects[self.current_sprite_idx][5]):
                if F[0] == t:
                    self.spriteObjects[self.current_sprite_idx][5][i][2] = curve_actions[c]
                    self.TimeCalc(self.CURRENT_TIME)

    def OBJECT_MENU(self, pos):
        index = self.OBJECTS.indexAt(pos)
        if not index.isValid():
            return
        I = index.data(Qt.ItemDataRole.UserRole)
        menu = QMenu()

        new_parent = menu.addMenu("SET PARENT")
        remO = menu.addAction("Remove")
        NODE_actions = {}

        blocked = [I] # to avoid having to do 500 for loop checks
        for node in blocked:
            blocked.extend(self.objecthiarchy[node])

        for k in self.objecthiarchy:
            if k in blocked or I in self.objecthiarchy[k]:
                continue
            NODE_actions[new_parent.addAction(self.spriteObjects[k][0])] = k
        NODE_actions[new_parent.addAction("None")] = -1
        c = menu.exec(self.OBJECTS.viewport().mapToGlobal(pos))

        if c == remO:
            REMOVE = QMessageBox.question(
                self,
                "Are you sure?",
                "Are you sure you want to delete object (note that it will delete its children)?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            if REMOVE == QMessageBox.StandardButton.Yes:
                gone = [I]
                for g in gone:
                    gone.extend(self.objecthiarchy[g])
                    del self.spriteObjects[g]
                self.scene.removeItem(self.spriteObjects[I][4])
                del self.objecthiarchy[I]
                for k in self.objecthiarchy:
                    if k in gone or I in self.objecthiarchy[k]:
                        continue
                    NODE_actions[new_parent.addAction(self.spriteObjects[k][0])] = k
                self.PROPmodel.clear()
                self.rebuild_objecttree()
                self.rebuild_timeline()
        elif c in NODE_actions:
            X = NODE_actions[c]
            self.set_parent(I, X)

    def set_parent(self, I, X): # so i moved the parent child system to here to be able to allow drag and drop (cuz why not)
        for children in self.objecthiarchy.values():
            if I in children:
                children.remove(I)
        if X != -1: # for removing it form any parent
            self.objecthiarchy[X].append(I)

        obj = self.spriteObjects[I]
        child = obj[4]
        scene_pos = child.scenePos()
        parent_item = None if X == -1 else self.spriteObjects[X][4]
        child.setParentItem(parent_item)

        new_pos = scene_pos if parent_item is None else parent_item.mapFromScene(scene_pos)
        shift = new_pos - obj[3]
        obj[3] = new_pos
        child.setPos(new_pos)
        for key in obj[5]:
            key[1][2] = key[1][2] + shift

        self.rebuild_objecttree()
        self.sync_props()
    
    def showframe(self, obj):
        frames = obj[1]
        col = min(obj[6][0], len(frames[0]) - 1)
        row = min(obj[6][1], len(frames) - 1)
        obj[6] = [col, row]
        obj[4].setPixmap(frames[row][col])
    
    def HOLDTIME(self, b, timer, kf):
        timer.setInterval(16)
        lo, hi, width = self.TIME.minimum(), self.TIME.maximum(), self.TIME.width()
        x = clamp(self.TIME.mapFromGlobal(QCursor.pos()).x(), 0, width)
        new = QStyle.sliderValueFromPosition(lo, hi, x, width)
        keys = self.spriteObjects[self.current_sprite_idx][5]
        if all(k[0] != new for k in keys): # just found out about all()
            kf[0] = new
            b.setText(str(new))
            b.move(QStyle.sliderPositionFromValue(lo, hi, new, width) - 50, b.y())
            self.TIME.setValue(new)

    def RELEASE(self, timer):
        timer.stop()
        self.spriteObjects[self.current_sprite_idx][5].sort(key=lambda k: k[0])
        self.rebuild_timeline()
        self.TimeCalc(self.CURRENT_TIME)
    
    def sync_props(self): # cuz turns out i can't code
        if not self.spriteObjects or self.PROPmodel.rowCount() < 2:
            return
        obj = self.spriteObjects[self.current_sprite_idx]
        pos = self.PROPmodel.item(0, 0)
        anim = self.PROPmodel.item(1, 0)
        z = self.PROPmodel.item(2,1)

        self.PROPmodel.blockSignals(True)
        pos.child(0, 1).setText(str(obj[3].x())) # this is similar to how godot handles children i am getting there
        pos.child(1, 1).setText(str(obj[3].y()))
        anim.child(2, 1).setText(str(obj[6][0]))
        anim.child(2, 2).setText(str(obj[6][1]))
        anim.child(0, 1).setText(str(len(obj[1][0])))
        anim.child(1, 1).setText(str(len(obj[1])))
        z.setText(str(obj[8]))
        self.PROPmodel.blockSignals(False)
        self.PROP.viewport().update()
    
    def drawing_reorder(self):
        for c in self.objecthiarchy.keys():
            obj = self.spriteObjects[c][4]
            obj.setZValue(self.spriteObjects[c][8])


app = QApplication(sys.argv)
window = MAIN()
window.show()
sys.exit(app.exec())
