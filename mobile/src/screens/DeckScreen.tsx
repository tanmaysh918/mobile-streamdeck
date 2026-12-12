import { MaterialIcons } from '@expo/vector-icons';
import * as Haptics from 'expo-haptics';
import { useKeepAwake } from 'expo-keep-awake';
import React, { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView, useSafeAreaInsets } from 'react-native-safe-area-context';

import type { ButtonConfig } from '../../../shared/protocol';
import { DeckGrid } from '../components/DeckGrid';
import { SidebarDrawer } from '../components/SidebarDrawer';
import { ToastBanner } from '../components/ToastBanner';
import type { ConnectionStatus } from '../protocol/client';
import { resolveCurrentSurface, useDeckStore } from '../store/useDeckStore';
import { theme } from '../theme/tokens';

const STATUS_DOT: Record<ConnectionStatus, string> = {
  connected: theme.colors.success,
  connecting: theme.colors.warning,
  authenticating: theme.colors.warning,
  disconnected: theme.colors.danger,
  auth_error: theme.colors.danger,
};

export function DeckScreen() {
  useKeepAwake();
  const insets = useSafeAreaInsets();
  const sidebarLeft = Math.max(12, insets.left + 8);
  const sidebarTop = Math.max(10, insets.top + 8);

  const pairing = useDeckStore((s) => s.pairing);
  const status = useDeckStore((s) => s.status);
  const statusDetail = useDeckStore((s) => s.statusDetail);
  const config = useDeckStore((s) => s.config);
  const appIcons = useDeckStore((s) => s.appIcons);
  const runningAppIds = useDeckStore((s) => s.runningAppIds);
  const hasRunningAppSync = useDeckStore((s) => s.hasRunningAppSync);
  const activeProfileId = useDeckStore((s) => s.activeProfileId);
  const activePageIndex = useDeckStore((s) => s.activePageIndex);
  const folderStack = useDeckStore((s) => s.folderStack);
  const autoSwitchEnabled = useDeckStore((s) => s.autoSwitchEnabled);
  const foregroundApp = useDeckStore((s) => s.foregroundApp);
  const buttonStates = useDeckStore((s) => s.buttonStates);
  const toastMessage = useDeckStore((s) => s.toastMessage);
  const flashingErrorButtonId = useDeckStore((s) => s.flashingErrorButtonId);
  const flashingSuccessButtonId = useDeckStore((s) => s.flashingSuccessButtonId);

  const reconnect = useDeckStore((s) => s.reconnect);
  const unpair = useDeckStore((s) => s.unpair);
  const triggerButton = useDeckStore((s) => s.triggerButton);
  const dismissToast = useDeckStore((s) => s.dismissToast);
  const setActiveProfile = useDeckStore((s) => s.setActiveProfile);
  const setActivePageIndex = useDeckStore((s) => s.setActivePageIndex);
  const openFolder = useDeckStore((s) => s.openFolder);
  const popFolder = useDeckStore((s) => s.popFolder);
  const setAutoSwitchEnabled = useDeckStore((s) => s.setAutoSwitchEnabled);

  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [swipeHud, setSwipeHud] = useState<string | null>(null);
  const hudTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    return () => {
      if (hudTimer.current) clearTimeout(hudTimer.current);
    };
  }, []);

  const showSwipeHud = (text: string) => {
    if (hudTimer.current) clearTimeout(hudTimer.current);
    setSwipeHud(text);
    hudTimer.current = setTimeout(() => setSwipeHud(null), 1100);
  };

  const { profile, folderTitle, surfacePage } = resolveCurrentSurface(
    config,
    activeProfileId,
    activePageIndex,
    folderStack
  );

  const handlePressButton = (btn: ButtonConfig) => {
    if (btn.action.type === 'folder') {
      openFolder(btn.id);
      return;
    }

    if (btn.action.type === 'page_switch') {
      const targetProfile = btn.action.params.profileId;
      if (typeof targetProfile === 'string' && targetProfile) {
        setActiveProfile(targetProfile);
        return;
      }
      const totalPages = profile?.pages.length ?? 1;
      const dir = btn.action.params.direction;
      if (dir === 'prev') {
        setActivePageIndex((activePageIndex - 1 + totalPages) % totalPages);
      } else {
        setActivePageIndex((activePageIndex + 1) % totalPages);
      }
      return;
    }

    if (btn.action.type === 'media' && btn.action.params.command === 'set_volume') {
      return;
    }

    void triggerButton(btn.id, 'tap');
  };

  const handleSwipePage = (direction: 'prev' | 'next') => {
    if (folderStack.length > 0 || !profile || profile.pages.length <= 1) return;
    const total = profile.pages.length;
    const nextIdx =
      direction === 'next'
        ? (activePageIndex + 1) % total
        : (activePageIndex - 1 + total) % total;
    setActivePageIndex(nextIdx);
    void Haptics.selectionAsync();
    const nextPage = profile.pages[nextIdx];
    if (nextPage) {
      showSwipeHud(`${profile.name} · ${nextPage.name}`);
    }
  };

  const handleSwipeProfile = (direction: 'prev' | 'next') => {
    if (folderStack.length > 0 || !config || config.profiles.length <= 1) return;
    const profiles = config.profiles;
    const currentIdx = Math.max(
      0,
      profiles.findIndex((p) => p.id === (profile?.id ?? activeProfileId))
    );
    const nextIdx =
      direction === 'next'
        ? (currentIdx + 1) % profiles.length
        : (currentIdx - 1 + profiles.length) % profiles.length;
    const nextProfile = profiles[nextIdx];
    if (!nextProfile) return;
    setActiveProfile(nextProfile.id);
    void Haptics.selectionAsync();
    showSwipeHud(
      `${nextProfile.name}${nextProfile.pages[0] ? ` · ${nextProfile.pages[0].name}` : ''}`
    );
  };

  return (
    <SafeAreaView style={styles.safe} edges={['left', 'right']}>
      {/* Subtle studio ambient backdrop glows */}
      <View style={styles.ambientTop} pointerEvents="none" />
      <View style={styles.ambientBottom} pointerEvents="none" />

      {/* Top-left safe-area Sidebar handle (clear of landscape camera notch) */}
      <View
        style={[styles.leftEdgeDock, { top: sidebarTop, left: sidebarLeft }]}
        pointerEvents="box-none"
      >
        <Pressable
          accessibilityLabel="Open Sidebar"
          style={styles.sidebarArrowTab}
          onPress={() => setSidebarOpen(true)}
        >
          <View style={[styles.dot, { backgroundColor: STATUS_DOT[status] }]} />
          <MaterialIcons name="chevron-right" size={18} color={theme.colors.text} />
        </Pressable>
      </View>

      {folderTitle ? (
        <View style={[styles.floatingControls, { top: sidebarTop, left: sidebarLeft + 48 }]}>
          <Pressable style={styles.folderBackPill} onPress={popFolder}>
            <MaterialIcons name="arrow-back" size={14} color="#FFFFFF" />
            <Text style={styles.folderBackText} numberOfLines={1}>
              {folderTitle}
            </Text>
          </Pressable>
        </View>
      ) : null}

      {swipeHud ? (
        <View style={styles.swipeHud} pointerEvents="none">
          <Text style={styles.swipeHudText}>{swipeHud}</Text>
        </View>
      ) : null}

      {!config ? (
        <View style={styles.loading}>
          <ActivityIndicator size="large" color={theme.colors.accent} />
          <Text style={styles.loadingText}>
            {status === 'auth_error'
              ? statusDetail ?? 'Authentication rejected'
              : 'Loading deck from companion...'}
          </Text>
          {status !== 'connected' ? (
            <Pressable style={styles.retryBtn} onPress={reconnect}>
              <Text style={styles.retryText}>Reconnect</Text>
            </Pressable>
          ) : null}
        </View>
      ) : (
        <DeckGrid
          page={surfacePage}
          canSwipeHorizontal={folderStack.length === 0 && (profile?.pages.length ?? 0) > 1}
          canSwipeVertical={folderStack.length === 0 && (config?.profiles.length ?? 0) > 1}
          buttonStates={buttonStates}
          appIcons={appIcons}
          runningAppIds={hasRunningAppSync ? runningAppIds : undefined}
          disabled={status !== 'connected'}
          flashingErrorButtonId={flashingErrorButtonId}
          flashingSuccessButtonId={flashingSuccessButtonId}
          onPressButton={handlePressButton}
          onLongPressButton={(btn) => {
            void triggerButton(btn.id, 'long_press');
          }}
          onSetVolumeLevel={(btn, level) => {
            void triggerButton(btn.id, 'tap', { level });
          }}
          onSwipePage={folderStack.length === 0 ? handleSwipePage : undefined}
          onSwipeProfile={folderStack.length === 0 ? handleSwipeProfile : undefined}
        />
      )}

      <SidebarDrawer
        visible={sidebarOpen}
        status={status}
        statusDetail={statusDetail}
        serverName={pairing?.serverName}
        foregroundApp={foregroundApp}
        profiles={config?.profiles ?? []}
        activeProfile={profile}
        activePageIndex={activePageIndex}
        folderTitle={folderTitle}
        autoSwitchEnabled={autoSwitchEnabled}
        onSelectProfile={setActiveProfile}
        onSelectPage={setActivePageIndex}
        onPopFolder={popFolder}
        onToggleAutoSwitch={() => setAutoSwitchEnabled(!autoSwitchEnabled)}
        onReconnect={reconnect}
        onUnpair={() => void unpair()}
        onClose={() => setSidebarOpen(false)}
      />

      <ToastBanner message={toastMessage} onDismiss={dismissToast} />
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: {
    flex: 1,
    backgroundColor: '#06070B',
  },
  ambientTop: {
    position: 'absolute',
    top: -120,
    left: -80,
    width: 340,
    height: 340,
    borderRadius: 999,
    backgroundColor: 'rgba(76, 157, 255, 0.08)',
  },
  ambientBottom: {
    position: 'absolute',
    bottom: -140,
    right: -80,
    width: 360,
    height: 360,
    borderRadius: 999,
    backgroundColor: 'rgba(139, 124, 246, 0.07)',
  },
  leftEdgeDock: {
    position: 'absolute',
    left: 12,
    top: 10,
    zIndex: 20,
  },
  sidebarArrowTab: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 3,
    paddingHorizontal: 9,
    paddingVertical: 8,
    borderRadius: 12,
    backgroundColor: 'rgba(20, 24, 33, 0.82)',
    borderWidth: 1,
    borderColor: 'rgba(255, 255, 255, 0.16)',
  },
  floatingControls: {
    position: 'absolute',
    top: 10,
    left: 12,
    zIndex: 20,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  dot: {
    width: 6,
    height: 6,
    borderRadius: 999,
  },
  folderBackPill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: 999,
    backgroundColor: 'rgba(76, 157, 255, 0.28)',
    borderWidth: 1,
    borderColor: 'rgba(76, 157, 255, 0.5)',
    maxWidth: 160,
  },
  folderBackText: {
    color: '#FFFFFF',
    fontSize: 12,
    fontWeight: '700',
  },
  swipeHud: {
    position: 'absolute',
    top: 10,
    alignSelf: 'center',
    zIndex: 20,
    paddingHorizontal: 14,
    paddingVertical: 6,
    borderRadius: 999,
    backgroundColor: 'rgba(18, 22, 30, 0.86)',
    borderWidth: 1,
    borderColor: 'rgba(255, 255, 255, 0.12)',
  },
  swipeHudText: {
    color: theme.colors.text,
    fontSize: 12,
    fontWeight: '700',
  },
  loading: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    gap: theme.spacing.md,
    padding: theme.spacing.xl,
  },
  loadingText: {
    color: theme.colors.muted,
    fontSize: 14,
    textAlign: 'center',
  },
  retryBtn: {
    paddingHorizontal: 16,
    paddingVertical: 9,
    borderRadius: 999,
    backgroundColor: 'rgba(76, 157, 255, 0.2)',
    borderWidth: 1,
    borderColor: 'rgba(76, 157, 255, 0.45)',
  },
  retryText: {
    color: '#FFFFFF',
    fontSize: 13,
    fontWeight: '600',
  },
});
