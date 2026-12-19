param(
    [Parameter(Mandatory)][ValidateSet('extract','build','validate')][string]$Action,
    [Parameter(Mandatory)][string]$Project,
    [string]$Gam,
    [string]$Output
)

$ErrorActionPreference = 'Stop'
$sections = @('HEADER','SECURITY','CALENDAR','ENVIRONMENT','WEATHERZONES','FORCEVARIABLES','VARIABLES','MAP','OOB','EVENTS','SUPPLIES','REPLACEMENTS')

function Load-Xml([string]$Path) {
    $doc = [System.Xml.XmlDocument]::new()
    $doc.PreserveWhitespace = $false
    $doc.Load($Path)
    return $doc
}

function Save-Xml([System.Xml.XmlDocument]$Doc, [string]$Path) {
    $settings = [System.Xml.XmlWriterSettings]::new()
    $settings.Indent = $true
    $settings.Encoding = [System.Text.UTF8Encoding]::new($false)
    $settings.NewLineChars = "`n"
    $writer = [System.Xml.XmlWriter]::Create($Path, $settings)
    try { $Doc.Save($writer) } finally { $writer.Dispose() }
}

if ($Action -eq 'extract') {
    if (-not $Gam) { throw 'extract requires -Gam' }
    $source = Load-Xml (Resolve-Path -LiteralPath $Gam)
    if ($source.DocumentElement.LocalName -ne 'GAME') { throw 'Expected GAME root' }
    New-Item -ItemType Directory -Path $Project -Force | Out-Null
    $names = @()
    foreach ($node in $source.DocumentElement.ChildNodes) {
        if ($node.NodeType -ne [System.Xml.XmlNodeType]::Element) { continue }
        $name = $node.LocalName
        if ($name -notin $sections) { throw "Unrecognized section: $name" }
        $part = [System.Xml.XmlDocument]::new()
        $part.AppendChild($part.ImportNode($node, $true)) | Out-Null
        Save-Xml $part (Join-Path $Project "$name.xml")
        $names += $name
    }
    @{ root = 'GAME'; sections = $names } | ConvertTo-Json -Depth 3 | Set-Content -LiteralPath (Join-Path $Project 'manifest.json') -Encoding utf8
    Write-Output "Extracted $($names.Count) sections to $Project"
    return
}

$manifest = Get-Content -LiteralPath (Join-Path $Project 'manifest.json') -Raw | ConvertFrom-Json
if ($manifest.root -ne 'GAME') { throw 'Manifest root must be GAME' }
$result = [System.Xml.XmlDocument]::new()
$result.AppendChild($result.CreateXmlDeclaration('1.0','utf-8',$null)) | Out-Null
$root = $result.CreateElement('GAME')
$result.AppendChild($root) | Out-Null
foreach ($name in $manifest.sections) {
    if ($name -notin $sections) { throw "Unrecognized section: $name" }
    $part = Load-Xml (Join-Path $Project "$name.xml")
    if ($part.DocumentElement.LocalName -ne $name) { throw "Expected $name root in $name.xml" }
    $root.AppendChild($result.ImportNode($part.DocumentElement, $true)) | Out-Null
}

$map = $root.SelectSingleNode('MAP')
if (-not $map) { throw 'Missing MAP section' }
$width = [int]$map.Attributes['maxx'].Value - [int]$map.Attributes['minx'].Value + 1
$height = [int]$map.Attributes['maxy'].Value - [int]$map.Attributes['miny'].Value + 1
$cells = $map.SelectNodes('CELL').Count
if ($cells -ne $width * $height) { throw "MAP has $cells cells; expected $($width * $height)" }
$events = $root.SelectNodes('EVENTS/EVENT').Count
$units = $root.SelectNodes('OOB/*/FORMATION/UNIT').Count
if ($Action -eq 'build') {
    if (-not $Output) { throw 'build requires -Output' }
    Save-Xml $result $Output
    if ([IO.Path]::GetExtension($Output) -eq '.gam') {
        $mmlPath = [IO.Path]::ChangeExtension($Output, '.mml')
        $mapDoc = [System.Xml.XmlDocument]::new()
        $mapRoot = $mapDoc.CreateElement('GAME')
        $mapDoc.AppendChild($mapRoot) | Out-Null
        $mapRoot.AppendChild($mapDoc.ImportNode($map, $true)) | Out-Null
        Save-Xml $mapDoc $mmlPath
        Write-Output "Built $mmlPath"
    }
    Write-Output "Built $Output : $width x $height cells, $units units, $events events"
} else {
    Write-Output "Valid XML structure: $width x $height cells, $units units, $events events"
}
