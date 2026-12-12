import { StatusBar } from 'expo-status-bar';
import React, { useEffect } from 'react';
import { ActivityIndicator, StyleSheet, View } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { DeckScreen } from './src/screens/DeckScreen';
import { PairingScreen } from './src/screens/PairingScreen';
import { useDeckStore } from './src/store/useDeckStore';
import { theme } from './src/theme/tokens';

function Root() {
  const hydrated = useDeckStore((s) => s.hydrated);
  const pairing = useDeckStore((s) => s.pairing);
  const hydrate = useDeckStore((s) => s.hydrate);

  useEffect(() => {
    void hydrate();
  }, [hydrate]);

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
      <StatusBar style="light" />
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
