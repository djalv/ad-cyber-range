# PSScriptAnalyzer settings for every PowerShell script in the repo (Packer provisioning,
# Ansible win_shell helpers). Enforced in CI by the "PSScriptAnalyzer" job.
# Style rationale: docs/engineering/coding-standards.md#powershell
@{
    Severity            = @('Error', 'Warning', 'Information')
    IncludeDefaultRules = $true

    Rules               = @{
        PSUseConsistentIndentation = @{
            Enable              = $true
            Kind                = 'space'
            IndentationSize     = 4
            PipelineIndentation = 'IncreaseIndentationForFirstPipeline'
        }
        PSUseConsistentWhitespace  = @{
            Enable                                  = $true
            CheckOpenBrace                          = $true
            CheckOpenParen                          = $true
            CheckOperator                           = $true
            CheckSeparator                          = $true
            CheckInnerBrace                         = $true
            CheckPipe                               = $true
            # PSAlignAssignmentStatement aligns the = of a hashtable; without this the two rules
            # contradict each other on any hashtable whose keys differ in length.
            IgnoreAssignmentOperatorInsideHashTable = $true
        }
        PSPlaceOpenBrace           = @{
            Enable             = $true
            OnSameLine         = $true
            NewLineAfter       = $true
            IgnoreOneLineBlock = $true
        }
        PSPlaceCloseBrace          = @{
            Enable             = $true
            NewLineAfter       = $false
            IgnoreOneLineBlock = $true
        }
        PSAlignAssignmentStatement = @{
            Enable         = $true
            CheckHashtable = $true
        }
        PSUseCorrectCasing         = @{ Enable = $true }
        PSAvoidUsingCmdletAliases  = @{ Enable = $true }
        PSProvideCommentHelp       = @{
            Enable       = $true
            ExportedOnly = $false
            BlockComment = $true
            Placement    = 'begin'
        }
    }
}
