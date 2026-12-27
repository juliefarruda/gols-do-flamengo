# Baixa os gols feitos e sofridos pelo Flamengo (Brasileirao, PitchAPI).
# Acumula em dados/historico.json e gera site/dados.js. Roda no Windows e no GitHub Actions.
$ErrorActionPreference = 'Stop'
$k = $env:PITCHAPI_API_KEY
if (-not $k) { $k = ((Get-Content (Join-Path $PSScriptRoot '.env')) -split '=', 2)[1] }
function Get-Api($u) {
    for ($i = 1; ; $i++) {
        try {
            $r = Invoke-WebRequest -UseBasicParsing "https://api.pitchapi.dev/v1$u" -Headers @{ 'X-API-KEY' = $k }
            return ([Text.Encoding]::UTF8.GetString($r.RawContentStream.ToArray()) | ConvertFrom-Json).data
        } catch { if ($i -ge 3) { throw }; Start-Sleep -Seconds (5 * $i) }
    }
}

$arquivo = Join-Path $PSScriptRoot 'dados/historico.json'
$jogos = [ordered]@{}
if (Test-Path $arquivo) {
    (Get-Content -Raw -Encoding UTF8 $arquivo | ConvertFrom-Json) | ForEach-Object { $jogos[$_.id] = $_ }
}

$liga = (Get-Api '/leagues').leagues
if (-not $liga) { $liga = Get-Api '/leagues' }
$temporadas = ($liga | Where-Object id -eq 'l_1D8Xrl').seasons | Sort-Object | Select-Object -Last 2

$avisos = @()
foreach ($t in $temporadas) {
    foreach ($j in (Get-Api "/leagues/l_1D8Xrl/matches?season=$t").matches) {
        $casa = $j.home_team.name -eq 'Flamengo'
        if ($j.status -ne 'finished' -or (-not $casa -and $j.away_team.name -ne 'Flamengo')) { continue }
        $f = if ($casa) { $j.score_home } else { $j.score_away }
        $a = if ($casa) { $j.score_away } else { $j.score_home }
        $antigo = $jogos[$j.id]
        if ($antigo -and $antigo.f -eq $f -and $antigo.a -eq $a -and @($antigo.gols).Count -eq ($f + $a)) { continue }
        $fla = if ($casa) { $j.home_team.id } else { $j.away_team.id }
        $gols = @()
        if ($f + $a -gt 0) {
            $gols = @((Get-Api "/matches/$($j.id)/shots").periods | Where-Object { $_.period -notmatch 'Shootout' } |
                ForEach-Object { $_.shots } | Where-Object { $_.event_type -eq 'Goal' } | ForEach-Object {
                    $doFla = ($_.team_id -eq $fla) -ne [bool]$_.is_own_goal
                    [pscustomobject]@{
                        id = $_.id; pro = $doFla; contra = [bool]$_.is_own_goal; min = $_.minute
                        quem = $_.player.name; foto = $_.player.image_url; goleiro = $_.keeper.name
                        x = $_.x; y = $_.y; gy = $_.goal_crossed_y; gz = $_.goal_crossed_z
                        area = [bool]$_.is_inside_box; parte = $_.shot_type; lance = $_.situation; xg = $_.expected_goals
                    }
                })
            Start-Sleep -Milliseconds 150
        }
        $pro = @($gols | Where-Object pro).Count
        if ($pro -ne $f -or ($gols.Count - $pro) -ne $a) { $avisos += "$($j.date): placar $f x $a, chutes $pro x $($gols.Count - $pro)" }
        $jogos[$j.id] = [pscustomobject]@{
            id = $j.id; t = $t; data = $j.date; casa = $casa; f = $f; a = $a
            adv = $(if ($casa) { $j.away_team.name } else { $j.home_team.name }); gols = $gols
        }
    }
}

# Titulares do Flamengo (nome e lugar no campo), para os perfis de jogador.
foreach ($v in $jogos.Values) {
    if ($v.PSObject.Properties['tit']) { continue }
    try {
        $m = Get-Api "/matches/$($v.id)/lineups"
        $lado = if ($v.casa) { $m.home } else { $m.away }
        $tit = @($lado.starters | ForEach-Object { [pscustomobject]@{ n = $_.name; x = $_.pitch_x; y = $_.pitch_y } })
        if ($tit.Count) { $v | Add-Member -NotePropertyName tit -NotePropertyValue $tit }
    } catch { $avisos += "$($v.data): sem escalacao" }
    Start-Sleep -Milliseconds 150
}

foreach ($v in $jogos.Values) { if ($v.data -is [datetime]) { $v.data = $v.data.ToString('yyyy-MM-dd') } }
$lista = @($jogos.Values | Sort-Object data)
$json = ConvertTo-Json -InputObject $lista -Depth 6 -Compress
New-Item -ItemType Directory -Force (Join-Path $PSScriptRoot 'dados'), (Join-Path $PSScriptRoot 'site') | Out-Null
[IO.File]::WriteAllText($arquivo, $json)
# Libertadores e Copa do Brasil (ver copas.py). Se a Wikipedia falhar, fica o que ja estava salvo.
python -I (Join-Path $PSScriptRoot 'copas.py')
if ($LASTEXITCODE) { $avisos += 'copas: nao atualizou' }
$copas = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'dados/copas.json'))
# 2014 a 2024 vem de dados/antigo.json (ver importar-antigo.py)
$antigos = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'dados/antigo.json'))
[IO.File]::WriteAllText((Join-Path $PSScriptRoot 'site/dados.js'), "window.JOGOS=$antigos.concat($json, $copas).sort((a,b)=>a.data.localeCompare(b.data));")

"jogos: $($lista.Count)"
$lista | Group-Object t | ForEach-Object {
    "$($_.Name): feitos $(($_.Group | Measure-Object f -Sum).Sum), sofridos $(($_.Group | Measure-Object a -Sum).Sum)"
}
"avisos: $($avisos.Count)"; $avisos
