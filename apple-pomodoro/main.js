const { app, BrowserWindow, Tray, Menu, nativeImage, ipcMain } = require('electron');
const path = require('path');

let win = null;
let tray = null;

function createWindow() {
  const icon = nativeImage.createEmpty();

  win = new BrowserWindow({
    width: 360,
    height: 520,
    resizable: false,
    frame: false,           // 无边框窗口
    transparent: true,       // 透明背景（毛玻璃效果）
    alwaysOnTop: false,      // 默认不置顶，可通过托盘切换
    skipTaskbar: false,
    icon: icon,
    webPreferences: {
      nodeIntegration: false,
      contextIsolation: true,
      preload: path.join(__dirname, 'preload.js'),
    },
    // macOS 风格圆角（Windows 11 也支持）
    roundedCorners: true,
  });

  win.loadFile('index.html');

  // 不让窗口获得焦点时关闭（保持悬浮感）
  win.on('blur', () => {
    win.webContents.send('window-blur');
  });
  win.on('focus', () => {
    win.webContents.send('window-focus');
  });
}

function createTray() {
  // 创建一个 16x16 的简单图标
  const icon = nativeImage.createFromDataURL(
    'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAYAAAAf8/9hAAAARklEQVQ4T2NkoBAwUqifgXoGjBowasCAd4CxsTEDLSoBpTiYmpr+xzAMk4ahIxAaQLBixowZ/5OSkhgo9QkA/kgQPIcT8KsAAAAASUVORK5CYII='
  );

  tray = new Tray(icon);
  tray.setToolTip('番茄钟 - Pomodoro');

  const contextMenu = Menu.buildFromTemplate([
    {
      label: '显示窗口',
      click: () => {
        if (win) {
          win.show();
          win.focus();
        }
      },
    },
    {
      label: '窗口置顶',
      type: 'checkbox',
      checked: false,
      click: (menuItem) => {
        if (win) {
          win.setAlwaysOnTop(menuItem.checked);
        }
      },
    },
    { type: 'separator' },
    {
      label: '退出',
      click: () => {
        app.quit();
      },
    },
  ]);

  tray.setContextMenu(contextMenu);

  tray.on('click', () => {
    if (win) {
      if (win.isVisible()) {
        win.hide();
      } else {
        win.show();
        win.focus();
      }
    }
  });
}

// IPC 通信：前台请求置顶切换
ipcMain.on('toggle-always-on-top', (event, flag) => {
  if (win) {
    win.setAlwaysOnTop(flag);
  }
});

app.whenReady().then(() => {
  createWindow();
  createTray();
});

app.on('window-all-closed', (e) => {
  // 不退出，保留托盘图标
  // app.quit();
});

app.on('activate', () => {
  if (win === null) {
    createWindow();
  } else {
    win.show();
  }
});
