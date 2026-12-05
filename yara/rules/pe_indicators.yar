/*
 * CyberTrace AI - Defensive PE / EXE YARA Rules
 */

rule PE_Process_Injection_Indicators
{
    meta:
        description = "Detects cross-process memory allocation/injection API imports"
        severity = "medium"
        category = "process_injection"
        false_positive_note = "Debuggers, profilers, and installers may import these APIs."

    strings:
        $api1 = "VirtualAllocEx" ascii wide
        $api2 = "WriteProcessMemory" ascii wide
        $api3 = "CreateRemoteThread" ascii wide
        $api4 = "NtUnmapViewOfSection" ascii wide

    condition:
        uint16(0) == 0x5A4D and 2 of ($api*)
}

rule PE_Network_And_Execution_Combo
{
    meta:
        description = "Detects combined network download and process execution APIs"
        severity = "medium"
        category = "network_exec"
        false_positive_note = "Software updaters and package managers combine download and execution APIs."

    strings:
        $n1 = "URLDownloadToFile" ascii wide
        $n2 = "WinHttpOpen" ascii wide
        $e1 = "CreateProcess" ascii wide
        $e2 = "ShellExecute" ascii wide

    condition:
        uint16(0) == 0x5A4D and 1 of ($n*) and 1 of ($e*)
}
