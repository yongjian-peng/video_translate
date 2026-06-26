param(
    [string]$Video = "E:\Git\X2Twitter.com_DbeY8lP-ftPUS0YL_720p.mp4",
    [string]$Workdir = "E:\Git\video_translate_pipeline\jobs",
    [int]$SegmentSeconds = 60,
    [string]$Model = "small",
    [ValidateSet("deepl", "deeplx", "deepl-docker", "libretranslate", "openai", "none")]
    [string]$Translator = "deepl",
    [ValidateSet("dub", "subtitle", "both")]
    [string]$OutputMode = "both",
    [ValidateSet("all", "transcribe", "translate", "tts", "merge", "translate-merge", "tts-merge")]
    [string]$Stage = "all",
    [string]$DeepLApiUrl = "https://api-free.deepl.com/v2/translate",
    [string]$DeepLSourceLang = "EN",
    [string]$DeepLTargetLang = "ZH",
    [string]$DeepLXUrl = "http://192.168.126.135:1188/translate",
    [string]$DeepLXToken = "",
    [string]$DeepLXSourceLang = "EN",
    [string]$DeepLXTargetLang = "ZH",
    [string]$LibreTranslateUrl = "http://192.168.126.135:5000/translate",
    [string]$SourceLang = "en",
    [string]$TargetLang = "zh",
    [string]$Voice = "zh-CN-XiaoxiaoNeural",
    [string]$Rate = "+5%",
    [switch]$BurnSubtitles = $true,
    [string]$ForceStep = ""
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

# PowerShell 控制台使用 UTF-8，避免中文日志乱码。
chcp 65001 | Out-Null
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

if (!(Test-Path ".\.venv")) {
    py -3.11 -m venv .venv
}

.\.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

$argsList = @(
    ".\long_video_translate.py",
    "--video", $Video,
    "--workdir", $Workdir,
    "--segment-seconds", $SegmentSeconds,
    "--whisper-model", $Model,
    "--device", "cpu",
    "--compute-type", "int8",
    "--translator", $Translator,
    "--output-mode", $OutputMode,
    "--stage", $Stage,
    "--deepl-api-url", $DeepLApiUrl,
    "--deepl-source-lang", $DeepLSourceLang,
    "--deepl-target-lang", $DeepLTargetLang,
    "--deeplx-url", $DeepLXUrl,
    "--deeplx-source-lang", $DeepLXSourceLang,
    "--deeplx-target-lang", $DeepLXTargetLang,
    "--libretranslate-url", $LibreTranslateUrl,
    "--source-lang", $SourceLang,
    "--target-lang", $TargetLang,
    "--translate-timeout", "120",
    "--translate-sleep", "0.2",
    "--voice", $Voice,
    "--rate", $Rate
)

if ($DeepLXToken -ne "") {
    $argsList += @("--deeplx-token", $DeepLXToken)
}

if ($BurnSubtitles) {
    $argsList += "--burn-subtitles"
}

if ($ForceStep -ne "") {
    $argsList += @("--force-step", $ForceStep)
}

python @argsList
