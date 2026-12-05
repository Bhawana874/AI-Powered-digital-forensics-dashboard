/*
 * CyberTrace AI - Defensive Android APK / DEX YARA Rules
 * Matches identify static capabilities requiring human forensic verification.
 */

rule APK_Dynamic_Code_Loading
{
    meta:
        description = "Detects references to Android dynamic DEX/class loading APIs"
        severity = "medium"
        category = "dynamic_loading"
        false_positive_note = "Plugin frameworks and multi-dex loaders legitimately use DexClassLoader."

    strings:
        $d1 = "DexClassLoader" ascii
        $d2 = "PathClassLoader" ascii
        $d3 = "InMemoryDexClassLoader" ascii
        $d4 = "dalvik/system/DexFile" ascii

    condition:
        any of ($d*)
}

rule APK_SMS_And_Telephony_Access
{
    meta:
        description = "Detects Android SMS sending and telephony interception indicators"
        severity = "medium"
        category = "sms_telephony"
        false_positive_note = "Messaging clients and MDM apps legitimately use telephony APIs."

    strings:
        $s1 = "SmsManager" ascii
        $s2 = "sendTextMessage" ascii
        $s3 = "android.provider.Telephony.SMS_RECEIVED" ascii
        $s4 = "TelephonyManager" ascii

    condition:
        2 of ($s*)
}

rule APK_Accessibility_Overlay_Abuse_Pattern
{
    meta:
        description = "Detects combined accessibility service and system overlay indicators"
        severity = "high"
        category = "accessibility_overlay"
        false_positive_note = "Assistive tools and password managers use AccessibilityService."

    strings:
        $a1 = "AccessibilityService" ascii
        $a2 = "BIND_ACCESSIBILITY_SERVICE" ascii
        $a3 = "SYSTEM_ALERT_WINDOW" ascii
        $a4 = "TYPE_APPLICATION_OVERLAY" ascii

    condition:
        ($a1 or $a2) and ($a3 or $a4)
}

rule Generic_Embedded_Network_Urls
{
    meta:
        description = "Detects multiple embedded HTTP/HTTPS or .onion URLs"
        severity = "info"
        category = "network"
        false_positive_note = "Standard SDK telemetry and XML schemas contain URLs."

    strings:
        $http = /https?:\/\/[a-zA-Z0-9\.\-]{4,64}(\/[a-zA-Z0-9_\-\/\.\?=&%]{0,64})?/ ascii
        $onion = /[a-z2-7]{16,56}\.onion/ ascii

    condition:
        $onion or #http > 3
}
