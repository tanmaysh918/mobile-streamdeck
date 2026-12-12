import { requireOptionalNativeModule } from 'expo-modules-core';
import { StatusBar } from 'expo-status-bar';
import React, { useEffect, useRef } from 'react';
import { ActivityIndicator, AppState, Platform, StatusBar as RNStatusBar, StyleSheet, View } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { DeckScreen } from './src/screens/DeckScreen';
import { PairingScreen } from './src/screens/PairingScreen';
import { useDeckStore } from './src/store/useDeckStore';
import { theme } from './src/theme/tokens';

async function applyImmersiveFullscreen(): Promise<void> {
  try {
    RNStatusBar.setHidden(true, 'fade');
  } catch {
    // Ignore on platforms where hidden is static
  }
  if (Platform.OS === 'android') {
    try {
      const navBar = requireOptionalNativeModule<{
        setVisibilityAsync?: (visibility: 'visible' | 'hidden') => Promise<void>;
        setBehaviorAsync?: (behavior: 'overlay-swipe' | 'inset-swipe' | 'inset-touch') => Promise<void>;
      }>('ExpoNavigationBar');
      await navBar?.setBehaviorAsync?.('overlay-swipe');
      await navBar?.setVisibilityAsync?.('hidden');
    } catch {
      // ExpoNavigationBar unavailable in environments without native module
    }
  }
}

function Root() {
  const hydrated = useDeckStore((s) => s.hydrated);
  const pairing = useDeckStore((s) => s.pairing);
  const hydrate = useDeckStore((s) => s.hydrate);
  const syncOnForeground = useDeckStore((s) => s.syncOnForeground);
  const appStateRef = useRef(AppState.currentState);

  useEffect(() => {
    void hydrate();
    void applyImmersiveFullscreen();
  }, [hydrate]);

  useEffect(() => {
    const sub = AppState.addEventListener('change', (nextState) => {
      const prev = appStateRef.current;
      appStateRef.current = nextState;
      if (nextState === 'active') {
        void applyImmersiveFullscreen();
      }
      if (prev && /inactive|background/.test(prev) && nextState === 'active') {
        syncOnForeground();
      }
    });
    return () => sub.remove();
  }, [syncOnForeground]);

  if (!hydrated) {
    return (
      <View style={styles.splash}>
        <ActivityIndicator size="large" color={theme.colors.accent} />
      </View>
    );
  }

  return pairing ? <DeckScreen /> : <PairingScreen />;
}

export default function App() {
  return (
    <SafeAreaProvider>
      <StatusBar hidden style="light" />
      <Root />
    </SafeAreaProvider>
  );
}

const styles = StyleSheet.create({
  splash: {
    flex: 1,
    backgroundColor: theme.colors.bg,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
