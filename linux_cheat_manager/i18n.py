"""Translations for the Linux interface."""
LANGUAGE = "en"

# English UI strings are the stable translation keys.
STRINGS = {
    "Settings": ("设置", "設定"),
    "Bottles backend": ("Bottles 后端", "Bottles 後端"),
    "Refresh bottles": ("刷新容器", "重新整理容器"),
    "Bottle": ("容器", "容器"),
    "Choose Bottles program": ("选择 Bottles 程序", "選擇 Bottles 程式"),
    "Game: none selected": ("游戏：未选择", "遊戲：未選擇"),
    "Trainer profiles": ("修改器档案", "修改器設定檔"),
    "Add trainer": ("添加修改器", "新增修改器"),
    "Add native": ("添加 Linux 修改器", "新增 Linux 修改器"),
    "Edit": ("编辑", "編輯"),
    "Launch trainer": ("启动修改器", "啟動修改器"),
    "Launch game": ("启动游戏", "啟動遊戲"),
    "Remove profile": ("移除档案", "移除設定檔"),
    "Trainer source search": ("搜索修改器来源", "搜尋修改器來源"),
    "Game title": ("游戏名称", "遊戲名稱"),
    "Search": ("搜索", "搜尋"),
    "Download": ("下载", "下載"),
    "Check update": ("检查更新", "檢查更新"),
    "Launch WeMod": ("启动 WeMod", "啟動 WeMod"),
    "Launch Cheat Engine": ("启动 Cheat Engine", "啟動 Cheat Engine"),
    "Name": ("名称", "名稱"),
    "Trainer type": ("修改器类型", "修改器類型"),
    "Trainer path": ("修改器路径", "修改器路徑"),
    "Game program": ("游戏程序", "遊戲程式"),
    "Edit trainer profile": ("编辑修改器档案", "編輯修改器設定檔"),
    "Theme": ("主题", "主題"),
    "Language": ("语言", "語言"),
    "WeMod program": ("WeMod 程序", "WeMod 程式"),
    "Cheat Engine program": ("Cheat Engine 程序", "Cheat Engine 程式"),
    "Auto-update latest FLiNG version": ("自动更新 FLiNG 最新版本", "自動更新 FLiNG 最新版本"),
    "Save": ("保存", "儲存"),
    "Cancel": ("取消", "取消"),
}


def set_language(language):
    global LANGUAGE
    LANGUAGE = language


def tr(text):
    pair = STRINGS.get(text)
    if not pair or LANGUAGE == "en":
        return text
    return pair[0 if LANGUAGE == "zh_CN" else 1]


STRINGS.update({
    "Linux Cheat Manager": ("Linux 修改器管理器", "Linux 修改器管理器"),
    "Bottles program": ("Bottles 程序", "Bottles 程式"),
    "Select game": ("选择游戏", "選擇遊戲"),
    "Select release": ("选择版本", "選擇版本"),
    "Trainer version": ("修改器版本", "修改器版本"),
    "Trainer file": ("修改器文件", "修改器檔案"),
    "Trainer name": ("修改器名称", "修改器名稱"),
    "Select executable": ("选择可执行文件", "選擇執行檔"),
    "Select Windows trainer": ("选择 Windows 修改器", "選擇 Windows 修改器"),
    "Select Linux trainer": ("选择 Linux 修改器", "選擇 Linux 修改器"),
    "Optional Bottles program name": ("可选的 Bottles 程序名称", "選填 Bottles 程式名稱"),
    "Archive password": ("压缩包密码", "壓縮檔密碼"),
    "Optional ZIP password": ("可选的 ZIP 密码", "選填 ZIP 密碼"),
    "Bottle required": ("需要容器", "需要容器"),
    "Select a bottle first.": ("请先选择容器。", "請先選擇容器。"),
    "Game required": ("需要游戏", "需要遊戲"),
    "Edit the profile and enter its Bottles program name.": ("请编辑档案并输入 Bottles 程序名称。", "請編輯設定檔並輸入 Bottles 程式名稱。"),
    "Missing fields": ("缺少信息", "缺少資訊"),
    "Name and path are required, plus a bottle for Windows trainers.": ("需要名称和路径，Windows 修改器还需要容器。", "需要名稱和路徑，Windows 修改器還需要容器。"),
    "Profile error": ("档案错误", "設定檔錯誤"),
    "Save failed": ("保存失败", "儲存失敗"),
    "Launch failed": ("启动失败", "啟動失敗"),
    "Missing trainer": ("找不到修改器", "找不到修改器"),
    "Request failed": ("请求失败", "請求失敗"),
    "Download": ("下载", "下載"),
    "Check update": ("检查更新", "檢查更新"),
    "Game: ": ("游戏：", "遊戲："),
    "Found {count} bottles.": ("找到 {count} 个容器。", "找到 {count} 個容器。"),
    "Loading Bottles programs…": ("正在加载 Bottles 程序…", "正在載入 Bottles 程式…"),
    "Loading FLiNG releases…": ("正在加载 FLiNG 版本…", "正在載入 FLiNG 版本…"),
    "Downloading trainer…": ("正在下载修改器…", "正在下載修改器…"),
    "Downloaded and saved trainer profile.": ("已下载并保存修改器档案。", "已下載並儲存修改器設定檔。"),
    "Profile updated. Previous files remain in the library.": ("档案已更新。旧文件仍保留在资料库中。", "設定檔已更新。舊檔案仍保留在資料庫中。"),
    "This release is already installed.": ("此版本已安装。", "此版本已安裝。"),
    "No releases found.": ("未找到版本。", "找不到版本。"),
    "No supported FLiNG download links found.": ("未找到支持的 FLiNG 下载链接。", "找不到支援的 FLiNG 下載連結。"),
    "Select a FLiNG search result first.": ("请先选择 FLiNG 搜索结果。", "請先選擇 FLiNG 搜尋結果。"),
    "Select the game's bottle first.": ("请先选择游戏容器。", "請先選擇遊戲容器。"),
    "This profile has no FLiNG source page.": ("此档案没有 FLiNG 来源页面。", "此設定檔沒有 FLiNG 來源頁面。"),
    "Another download or update is running.": ("另一个下载或更新正在进行。", "另一個下載或更新正在進行。"),
    "Program names cannot be empty.": ("程序名称不能为空。", "程式名稱不能空白。"),
    "Restart the manager to apply theme and language changes.": ("重启管理器以应用主题和语言更改。", "重新啟動管理器以套用主題和語言變更。"),
    "Native trainer launch requested.": ("已请求启动 Linux 修改器。", "已要求啟動 Linux 修改器。"),
    "Game launch requested through Bottles.": ("已通过 Bottles 请求启动游戏。", "已透過 Bottles 要求啟動遊戲。"),
    "Launch requested through Bottles; check Bottles for errors.": ("已通过 Bottles 请求启动，请在 Bottles 中查看错误。", "已透過 Bottles 要求啟動，請在 Bottles 中查看錯誤。"),
    "No saved programs in this bottle. Add the game in Bottles first.": ("此容器没有保存的程序，请先在 Bottles 中添加游戏。", "此容器沒有儲存的程式，請先在 Bottles 中新增遊戲。"),
    "Game selected. New trainer profiles will remember it.": ("已选择游戏，新档案将记住此选择。", "已選擇遊戲，新設定檔將記住此選擇。"),
    "Wait for the current Bottles or search request to finish before closing.": ("请等待当前请求完成后关闭。", "請等待目前的請求完成後關閉。"),
    "Double-click a search result to open its source page.": ("双击搜索结果以打开来源页面。", "按兩下搜尋結果以開啟來源頁面。"),
})

STRINGS.update({
    "Open Cheat Engine table": ("打开 Cheat Engine 表", "開啟 Cheat Engine 表"),
    "Select Cheat Engine table": ("选择 Cheat Engine 表", "選擇 Cheat Engine 表"),
    "Windows table path": ("Windows 表路径", "Windows 表路徑"),
    "Confirm the table path as seen inside the bottle.": ("确认容器内的表文件路径。", "確認容器內的表格檔案路徑。"),
})

STRINGS.update({
    "Import archive": ("导入压缩包", "匯入壓縮檔"),
    "Import direct link": ("从直链导入", "從直連匯入"),
    "Select trainer archive": ("选择修改器压缩包", "選擇修改器壓縮檔"),
    "Public HTTPS ZIP or EXE link": ("公开的 HTTPS ZIP 或 EXE 链接", "公開的 HTTPS ZIP 或 EXE 連結"),
})
