import { CameraView, useCameraPermissions } from 'expo-camera';
import React, { useState } from 'react';
import {
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { parsePairingQr, useDeckStore } from '../store/useDeckStore';
import { theme } from '../theme/tokens';

export function PairingScreen() {
  const pairAndConnect = useDeckStore((s) => s.pairAndConnect);
  const [permission, requestPermission] = useCameraPermissions();
  const [manualMode, setManualMode] = useState(false);
  const [scannedLock, setScannedLock] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [host, setHost] = useState('');
  const [port, setPort] = useState('8475');
  const [relayUrl, setRelayUrl] = useState('');
  const [token, setToken] = useState('');
  const [jsonInput, setJsonInput] = useState('');

  const handleBarcodeScanned = async ({ data }: { data: string }) => {
    if (scannedLock) return;
    setScannedLock(true);
    setError(null);
    try {
      const payload = parsePairingQr(data);
      await pairAndConnect(payload);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Invalid pairing QR code');
      setTimeout(() => setScannedLock(false), 1500);
    }
  };

  const handleManualPair = async () => {
    setError(null);
    try {
      const payload = jsonInput.trim().startsWith('{')
        ? parsePairingQr(jsonInput.trim())
        : parsePairingQr(
            JSON.stringify({
              host: host.trim(),
              port: host.trim() ? Number(port.trim()) : undefined,
              relayUrl: relayUrl.trim() || undefined,
              token: token.trim(),
            })
          );
      await pairAndConnect(payload);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Invalid pairing details');
    }
  };

  return (
    <SafeAreaView style={styles.safe}>
      <KeyboardAvoidingView
        style={styles.flex}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      >
        <ScrollView contentContainerStyle={styles.container}>
          <View style={styles.badge}>
            <Text style={styles.badgeText}>WI-FI DECK</Text>
          </View>
          <Text style={styles.heading}>Pair Mobile Stream Deck</Text>
          <Text style={styles.subheading}>
            Start the desktop companion and scan the QR code in your terminal or at
            http://127.0.0.1:8475/qr.
          </Text>

          <View style={styles.modeRow}>
            <Pressable
              style={[styles.tab, !manualMode && styles.tabActive]}
              onPress={() => {
                setError(null);
                setManualMode(false);
              }}
            >
              <Text style={styles.tabText}>Scan QR Code</Text>
            </Pressable>
            <Pressable
              style={[styles.tab, manualMode && styles.tabActive]}
              onPress={() => {
                setError(null);
                setManualMode(true);
              }}
            >
              <Text style={styles.tabText}>Manual / JSON</Text>
            </Pressable>
          </View>

          {error ? <Text style={styles.error}>{error}</Text> : null}

          {!manualMode ? (
            <View style={styles.scannerBox}>
              {!permission ? (
                <Text style={styles.infoText}>Checking camera permission...</Text>
              ) : !permission.granted ? (
                <View style={styles.permissionCard}>
                  <Text style={styles.infoText}>
                    Camera permission is needed to scan your companion QR code.
                  </Text>
                  <Pressable style={styles.primaryBtn} onPress={requestPermission}>
                    <Text style={styles.primaryBtnText}>Grant Camera Access</Text>
                  </Pressable>
                </View>
              ) : (
                <>
                  <CameraView
                    style={styles.camera}
                    facing="back"
                    barcodeScannerSettings={{ barcodeTypes: ['qr'] }}
                    onBarcodeScanned={scannedLock ? undefined : handleBarcodeScanned}
                  />
                  <View style={styles.reticle} pointerEvents="none">
                    <View style={[styles.corner, styles.tl]} />
                    <View style={[styles.corner, styles.tr]} />
                    <View style={[styles.corner, styles.bl]} />
                    <View style={[styles.corner, styles.br]} />
                  </View>
                </>
              )}
            </View>
          ) : (
            <View style={styles.form}>
              <Text style={styles.label}>Quick Paste Pairing JSON (Optional)</Text>
              <TextInput
                style={styles.input}
                placeholder='{"host":"192.168.1.34","port":8475,"token":"..."}'
                placeholderTextColor={theme.colors.muted}
                autoCapitalize="none"
                autoCorrect={false}
                value={jsonInput}
                onChangeText={setJsonInput}
              />

              <Text style={styles.label}>Or Enter Companion LAN IP</Text>
              <TextInput
                style={styles.input}
                placeholder="192.168.1.34"
                placeholderTextColor={theme.colors.muted}
                autoCapitalize="none"
                autoCorrect={false}
                value={host}
                onChangeText={setHost}
              />

              <Text style={styles.label}>Cloudflare Relay WebSocket URL (Optional)</Text>
              <TextInput
                style={styles.input}
                placeholder="wss://mobile-deck-relay.you.workers.dev/ws?room=...&role=mobile"
                placeholderTextColor={theme.colors.muted}
                autoCapitalize="none"
                autoCorrect={false}
                value={relayUrl}
                onChangeText={setRelayUrl}
              />

              <View style={styles.row}>
                <View style={{ flex: 1 }}>
                  <Text style={styles.label}>Port</Text>
                  <TextInput
                    style={styles.input}
                    placeholder="8475"
                    placeholderTextColor={theme.colors.muted}
                    keyboardType="number-pad"
                    value={port}
                    onChangeText={setPort}
                  />
                </View>
                <View style={{ flex: 2 }}>
                  <Text style={styles.label}>Pairing Token</Text>
                  <TextInput
                    style={styles.input}
                    placeholder="Paste token"
                    placeholderTextColor={theme.colors.muted}
                    autoCapitalize="none"
                    autoCorrect={false}
                    value={token}
                    onChangeText={setToken}
                  />
                </View>
              </View>

              <Pressable style={styles.primaryBtn} onPress={handleManualPair}>
                <Text style={styles.primaryBtnText}>Connect & Pair</Text>
              </Pressable>
            </View>
          )}
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: {
    flex: 1,
    backgroundColor: theme.colors.bg,
  },
  flex: {
    flex: 1,
  },
  container: {
    flexGrow: 1,
    padding: theme.spacing.xl,
    justifyContent: 'center',
    maxWidth: 520,
    width: '100%',
    alignSelf: 'center',
  },
  badge: {
    alignSelf: 'flex-start',
    backgroundColor: theme.colors.accentSoft,
    borderColor: theme.colors.accent,
    borderWidth: 1,
    borderRadius: theme.radius.pill,
    paddingHorizontal: 10,
    paddingVertical: 4,
    marginBottom: 10,
  },
  badgeText: {
    color: '#93C5FD',
    fontSize: 11,
    fontWeight: '800',
    letterSpacing: 0.8,
  },
  heading: {
    color: theme.colors.text,
    fontSize: 26,
    fontWeight: '800',
    marginBottom: theme.spacing.xs,
  },
  subheading: {
    color: theme.colors.muted,
    fontSize: 14,
    lineHeight: 20,
    marginBottom: theme.spacing.lg,
  },
  modeRow: {
    flexDirection: 'row',
    backgroundColor: theme.colors.bezel,
    borderRadius: theme.radius.md,
    padding: 4,
    marginBottom: theme.spacing.lg,
    borderWidth: 1,
    borderColor: theme.colors.border,
  },
  tab: {
    flex: 1,
    paddingVertical: 10,
    borderRadius: theme.radius.sm,
    alignItems: 'center',
  },
  tabActive: {
    backgroundColor: theme.colors.capHi,
  },
  tabText: {
    color: theme.colors.text,
    fontWeight: '700',
    fontSize: 13,
  },
  scannerBox: {
    height: 320,
    borderRadius: theme.radius.xl,
    overflow: 'hidden',
    backgroundColor: theme.colors.panel,
    borderWidth: 1,
    borderColor: theme.colors.border,
    alignItems: 'center',
    justifyContent: 'center',
  },
  camera: {
    width: '100%',
    height: '100%',
  },
  reticle: {
    position: 'absolute',
    width: 200,
    height: 200,
  },
  corner: {
    position: 'absolute',
    width: 34,
    height: 34,
    borderColor: '#60A5FA',
  },
  tl: { top: 0, left: 0, borderTopWidth: 4, borderLeftWidth: 4, borderTopLeftRadius: 14 },
  tr: { top: 0, right: 0, borderTopWidth: 4, borderRightWidth: 4, borderTopRightRadius: 14 },
  bl: { bottom: 0, left: 0, borderBottomWidth: 4, borderLeftWidth: 4, borderBottomLeftRadius: 14 },
  br: { bottom: 0, right: 0, borderBottomWidth: 4, borderRightWidth: 4, borderBottomRightRadius: 14 },
  permissionCard: {
    padding: theme.spacing.lg,
    alignItems: 'center',
    gap: theme.spacing.md,
  },
  infoText: {
    color: theme.colors.muted,
    textAlign: 'center',
    fontSize: 14,
  },
  form: {
    gap: theme.spacing.sm,
  },
  row: {
    flexDirection: 'row',
    gap: 10,
  },
  label: {
    color: theme.colors.muted,
    fontSize: 12,
    fontWeight: '700',
    marginTop: theme.spacing.xs,
  },
  input: {
    backgroundColor: theme.colors.panel,
    borderColor: theme.colors.border,
    borderWidth: 1,
    borderRadius: theme.radius.sm,
    color: theme.colors.text,
    paddingHorizontal: theme.spacing.md,
    paddingVertical: 12,
    fontSize: 14,
  },
  primaryBtn: {
    backgroundColor: theme.colors.accent,
    borderRadius: theme.radius.md,
    paddingVertical: 14,
    paddingHorizontal: 20,
    alignItems: 'center',
    marginTop: theme.spacing.md,
  },
  primaryBtnText: {
    color: '#FFFFFF',
    fontWeight: '700',
    fontSize: 15,
  },
  error: {
    color: '#FCA5A5',
    backgroundColor: '#450A0A',
    borderColor: theme.colors.danger,
    borderWidth: 1,
    borderRadius: theme.radius.sm,
    padding: theme.spacing.sm,
    marginBottom: theme.spacing.md,
    fontSize: 13,
  },
});
