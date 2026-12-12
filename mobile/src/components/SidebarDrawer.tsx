import { MaterialIcons } from '@expo/vector-icons';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  Animated,
  Easing,
  PanResponder,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';

import type { ProfileConfig } from '../../../shared/protocol';
import type { ConnectionStatus } from '../protocol/client';
import { theme } from '../theme/tokens';

interface SidebarDrawerProps {
  visible: boolean;
  status: ConnectionStatus;
  statusDetail: string | null;
  serverName?: string;
  foregroundApp: { appId: string; title: string } | null;
  profiles: ProfileConfig[];
  activeProfile: ProfileConfig | null;
  activePageIndex: number;
  folderTitle: string | null;
  autoSwitchEnabled: boolean;
  onSelectProfile: (profileId: string) => void;
  onSelectPage: (index: number) => void;
  onPopFolder: () => void;
  onToggleAutoSwitch: () => void;
  onReconnect: () => void;
  onUnpair: () => void;
  onClose: () => void;
}

const DRAWER_WIDTH = 290;

const STATUS_DOT: Record<ConnectionStatus, string> = {
  connected: theme.colors.success,
  connecting: theme.colors.warning,
  authenticating: theme.colors.warning,
  disconnected: theme.colors.danger,
  auth_error: theme.colors.danger,
};

export function SidebarDrawer({
  visible,
  status,
  statusDetail,
  serverName,
  foregroundApp,
  profiles,
  activeProfile,
  activePageIndex,
  folderTitle,
  autoSwitchEnabled,
  onSelectProfile,
  onSelectPage,
  onPopFolder,
  onToggleAutoSwitch,
  onReconnect,
  onUnpair,
  onClose,
}: SidebarDrawerProps) {
  const [rendered, setRendered] = useState(visible);
  const slideAnim = useRef(new Animated.Value(visible ? 0 : -DRAWER_WIDTH)).current;
  const backdropAnim = useRef(new Animated.Value(visible ? 1 : 0)).current;

  useEffect(() => {
    if (visible) {
      setRendered(true);
      Animated.parallel([
        Animated.spring(slideAnim, {
          toValue: 0,
          damping: 24,
          stiffness: 300,
          mass: 0.68,
          useNativeDriver: true,
        }),
        Animated.timing(backdropAnim, {
          toValue: 1,
          duration: 180,
          easing: Easing.out(Easing.cubic),
          useNativeDriver: true,
        }),
      ]).start();
    } else if (rendered) {
      Animated.parallel([
        Animated.timing(slideAnim, {
          toValue: -DRAWER_WIDTH,
          duration: 180,
          easing: Easing.in(Easing.cubic),
          useNativeDriver: true,
        }),
        Animated.timing(backdropAnim, {
          toValue: 0,
          duration: 170,
          easing: Easing.in(Easing.quad),
          useNativeDriver: true,
        }),
      ]).start(({ finished }) => {
        if (finished) setRendered(false);
      });
    }
  }, [visible, rendered, slideAnim, backdropAnim]);

  const swipeCloseResponder = useMemo(
    () =>
      PanResponder.create({
        onMoveShouldSetPanResponder: (_evt, gs) => gs.dx < -10 && Math.abs(gs.dy) < 20,
        onPanResponderMove: (_evt, gs) => {
          if (gs.dx < 0) {
            const clamped = Math.max(-DRAWER_WIDTH, gs.dx);
            slideAnim.setValue(clamped);
            backdropAnim.setValue(Math.max(0, 1 + clamped / DRAWER_WIDTH));
          }
        },
        onPanResponderRelease: (_evt, gs) => {
          if (gs.dx < -60 || gs.vx < -0.45) {
            onClose();
          } else {
            Animated.parallel([
              Animated.spring(slideAnim, {
                toValue: 0,
                damping: 24,
                stiffness: 300,
                mass: 0.65,
                useNativeDriver: true,
              }),
              Animated.timing(backdropAnim, {
                toValue: 1,
                duration: 140,
                useNativeDriver: true,
              }),
            ]).start();
          }
        },
      }),
    [onClose, slideAnim, backdropAnim]
  );

  if (!rendered) return null;

  const statusHeadline =
    status === 'connected'
      ? serverName ?? 'Connected'
      : status === 'auth_error'
        ? 'Auth Failed'
        : statusDetail ?? 'Reconnecting...';

  return (
    <View style={styles.overlayRoot} pointerEvents="auto">
      <Animated.View style={[styles.backdrop, { opacity: backdropAnim }]}>
        <Pressable style={StyleSheet.absoluteFill} onPress={onClose} />
      </Animated.View>

      <Animated.View
        {...swipeCloseResponder.panHandlers}
        style={[styles.drawer, { transform: [{ translateX: slideAnim }] }]}
      >
        <View style={styles.header}>
          <View style={styles.statusRow}>
            <View style={[styles.dot, { backgroundColor: STATUS_DOT[status] }]} />
            <View style={{ flex: 1 }}>
              <Text style={styles.serverName} numberOfLines={1}>
                {statusHeadline}
              </Text>
              {foregroundApp ? (
                <Text style={styles.fgText} numberOfLines={1}>
                  {foregroundApp.title}
                </Text>
              ) : null}
            </View>
          </View>
          <Pressable style={styles.closeBtn} onPress={onClose}>
            <MaterialIcons name="chevron-left" size={20} color={theme.colors.text} />
          </Pressable>
        </View>

        <ScrollView showsVerticalScrollIndicator={false} contentContainerStyle={styles.scrollBody}>
          {folderTitle ? (
            <Pressable
              style={styles.folderBackBtn}
              onPress={() => {
                onPopFolder();
                onClose();
              }}
            >
              <MaterialIcons name="arrow-back" size={16} color="#FFFFFF" />
              <Text style={styles.folderBackText} numberOfLines={1}>
                Back from {folderTitle}
              </Text>
            </Pressable>
          ) : null}

          <Text style={styles.sectionLabel}>Profiles (Vertical Swipe)</Text>
          <View style={styles.group}>
            {profiles.map((p) => {
              const active = p.id === activeProfile?.id;
              return (
                <Pressable
                  key={p.id}
                  style={[styles.item, active && styles.itemActive]}
                  onPress={() => {
                    onSelectProfile(p.id);
                    onClose();
                  }}
                >
                  <MaterialIcons
                    name="layers"
                    size={16}
                    color={active ? theme.colors.accent : theme.colors.muted}
                  />
                  <Text style={[styles.itemText, active && styles.itemTextActive]} numberOfLines={1}>
                    {p.name}
                  </Text>
                  <Text style={styles.countBadge}>{p.pages.length}</Text>
                </Pressable>
              );
            })}
          </View>

          {activeProfile ? (
            <>
              <Text style={styles.sectionLabel}>
                Pages in {activeProfile.name} (Horizontal Swipe)
              </Text>
              <View style={styles.group}>
                {activeProfile.pages.map((pg, idx) => {
                  const active = idx === activePageIndex && !folderTitle;
                  return (
                    <Pressable
                      key={pg.id}
                      style={[styles.item, active && styles.itemActive]}
                      onPress={() => {
                        onSelectPage(idx);
                        onClose();
                      }}
                    >
                      <MaterialIcons
                        name="grid-view"
                        size={16}
                        color={active ? theme.colors.accent : theme.colors.muted}
                      />
                      <Text
                        style={[styles.itemText, active && styles.itemTextActive]}
                        numberOfLines={1}
                      >
                        {pg.name}
                      </Text>
                      <Text style={styles.countBadge}>
                        {pg.rows}×{pg.cols}
                      </Text>
                    </Pressable>
                  );
                })}
              </View>
            </>
          ) : null}

          <Text style={styles.sectionLabel}>Companion</Text>
          <View style={styles.group}>
            <Pressable style={styles.item} onPress={onToggleAutoSwitch}>
              <MaterialIcons
                name="auto-awesome"
                size={16}
                color={autoSwitchEnabled ? theme.colors.success : theme.colors.muted}
              />
              <Text style={styles.itemText}>Auto-Switch Profiles</Text>
              <Text
                style={[
                  styles.toggleVal,
                  { color: autoSwitchEnabled ? theme.colors.success : theme.colors.muted },
                ]}
              >
                {autoSwitchEnabled ? 'ON' : 'OFF'}
              </Text>
            </Pressable>

            {status !== 'connected' ? (
              <Pressable
                style={styles.item}
                onPress={() => {
                  onReconnect();
                  onClose();
                }}
              >
                <MaterialIcons name="refresh" size={16} color={theme.colors.warning} />
                <Text style={styles.itemText}>Reconnect</Text>
              </Pressable>
            ) : null}

            <Pressable
              style={[styles.item, styles.dangerItem]}
              onPress={() => {
                onClose();
                onUnpair();
              }}
            >
              <MaterialIcons name="link-off" size={16} color={theme.colors.danger} />
              <Text style={[styles.itemText, { color: '#FCA5A5' }]}>Unpair Companion</Text>
            </Pressable>
          </View>
        </ScrollView>
      </Animated.View>
    </View>
  );
}

const styles = StyleSheet.create({
  overlayRoot: {
    ...StyleSheet.absoluteFill,
    zIndex: 40,
    flexDirection: 'row',
  },
  backdrop: {
    ...StyleSheet.absoluteFill,
    backgroundColor: 'rgba(4, 6, 10, 0.66)',
  },
  drawer: {
    width: DRAWER_WIDTH,
    maxWidth: '78%',
    height: '100%',
    backgroundColor: '#10131B',
    borderRightWidth: 1,
    borderRightColor: 'rgba(255,255,255,0.1)',
    paddingTop: 18,
    paddingHorizontal: 14,
    paddingBottom: 16,
    shadowColor: '#000',
    shadowOpacity: 0.65,
    shadowRadius: 20,
    shadowOffset: { width: 8, height: 0 },
    elevation: 16,
  },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingBottom: 12,
    borderBottomWidth: 1,
    borderBottomColor: 'rgba(255,255,255,0.08)',
  },
  statusRow: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
  },
  dot: {
    width: 9,
    height: 9,
    borderRadius: 999,
  },
  serverName: {
    color: theme.colors.text,
    fontSize: 14,
    fontWeight: '700',
  },
  fgText: {
    color: theme.colors.muted,
    fontSize: 11,
    marginTop: 1,
  },
  closeBtn: {
    padding: 5,
    borderRadius: 999,
    backgroundColor: 'rgba(255,255,255,0.06)',
  },
  scrollBody: {
    paddingVertical: 12,
    gap: 8,
  },
  folderBackBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    backgroundColor: theme.colors.accent,
    paddingHorizontal: 12,
    paddingVertical: 10,
    borderRadius: 12,
    marginBottom: 4,
  },
  folderBackText: {
    color: '#FFFFFF',
    fontSize: 13,
    fontWeight: '700',
    flex: 1,
  },
  sectionLabel: {
    color: theme.colors.muted,
    fontSize: 10,
    fontWeight: '700',
    textTransform: 'uppercase',
    letterSpacing: 0.7,
    marginTop: 6,
    marginBottom: 2,
    paddingHorizontal: 4,
  },
  group: {
    gap: 4,
  },
  item: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    paddingHorizontal: 10,
    paddingVertical: 9,
    borderRadius: 12,
    backgroundColor: 'rgba(255,255,255,0.03)',
  },
  itemActive: {
    backgroundColor: 'rgba(76, 157, 255, 0.16)',
    borderWidth: 1,
    borderColor: 'rgba(76, 157, 255, 0.35)',
  },
  itemText: {
    flex: 1,
    color: theme.colors.text,
    fontSize: 13,
    fontWeight: '600',
  },
  itemTextActive: {
    color: '#FFFFFF',
  },
  countBadge: {
    color: theme.colors.muted,
    fontSize: 11,
    fontWeight: '600',
  },
  toggleVal: {
    fontSize: 11,
    fontWeight: '700',
  },
  dangerItem: {
    backgroundColor: 'rgba(242, 84, 91, 0.08)',
  },
});
