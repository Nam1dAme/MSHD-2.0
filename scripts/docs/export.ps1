param([string]$Filter = '*')
# 使用本机 Word 更新目录和页码，导出前关闭宏和交互提示。
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$target = Join-Path $root 'tmp\word'
New-Item -ItemType Directory -Force -Path $target | Out-Null
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
$word.AutomationSecurity = 3
try {
    foreach ($file in (Get-ChildItem -Path "$root\docs\word\$Filter.docx")) {
        $doc = $word.Documents.Open($file.FullName, $false, $false, $false)
        try {
            $doc.Repaginate()
            $toc = $doc.TablesOfContents.Item(1)
            $toc.Update()
            $format = $toc.Range.ParagraphFormat
            $format.SpaceAfter = 0
            $format.SpaceBefore = 0
            $format.LineSpacingRule = 4
            $format.LineSpacing = 16
            $doc.Repaginate()
            $doc.TablesOfContents.Item(1).UpdatePageNumbers()
            $doc.Save()
            $pdf = Join-Path $target ($file.BaseName + '.pdf')
            $doc.ExportAsFixedFormat($pdf, 17)
            Write-Output "$pdf exported"
        } finally {
            $doc.Close(0)
        }
    }
} finally {
    $word.Quit()
}