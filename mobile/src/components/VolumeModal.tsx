import React, { useRef, useState } from 'react';
import {
  Modal,
  PanResponder,
  Pressable,
  StyleSheet,
  Text,
  View,
} from 'react-native';

import { theme } from '../theme/tokens';

interface VolumeModalProps {
  visible: boolean;
  initialLevel?: number;
  onSelectLevel: (level: number) => void;
  onClose: () => void;
}

const PRESETS = [0, 25, 50, 75, 100];

export function VolumeModal({
  visible,
  initialLevel = 50,
  onSelectLevel,
  onClose,
}: VolumeModalProps) {
  const [level, setLevel] = useState(initialLevel);
  const trackWidthRef = useRef(260);
  const latestLevelRef = useRef(initialLevel);

  const clampLevel = (raw: number) => Math.max(0, Math.min(100, Math.round(raw)));

  const updateFromTouchX = (x: number, commit: boolean) => {
    const pct = clampLevel((x / Math.max(1, trackWidthRef.current)) * 100);
    latestLevelRef.current = pct;
    setLevel(pct);
    if (commit) {
      onSelectLevel(pct);
    }
  };

  const panResponder = useRef(
    PanResponder.create({
      onStartShouldSetPanResponder: () => true,
      onMoveShouldSetPanResponder: () => true,
      onPanResponderGrant: (evt) => {
        updateFromTouchX(evt.nativeEvent.locationX, false);
      },
      onPanResponderMove: (evt) => {
        updateFromTouchX(evt.nativeEvent.locationX, false);
      },
      onPanResponderRelease: () => {
        onSelectLevel(latestLevelRef.current);
      },
    })
  ).current;

  const stepBy = (delta: number) => {
    const next = clampLevel(level + delta);
    latestLevelRef.current = next;
    setLevel(next);
    onSelectLevel(next);
  };

  return (
    <Modal visible={visible} transparent animationType="fade" onRequestClose={onClose}>
      <Pressable style={styles.backdrop} onPress={onClose}>
        <Pressable style={styles.card} onPress={(e) => e.stopPropagation()}>
          <Text style={styles.title}>Output Volume</Text>
          <Text style={styles.percent}>{level}%</Text>

          <View
            style={styles.track}
            onLayout={(e) => {
              trackWidthRef.current = e.nativeEvent.layout.width;
            }}
            {...panResponder.panHandlers}
          >
            <View style={[styles.fill, { width: `${level}%` }]} />
          </View>

          <View style={styles.row}>
            <Pressable style={styles.stepBtn} onPress={() => stepBy(-5)}>
              <Text style={styles.btnText}>-5%</Text>
            </Pressable>
            <Pressable style={styles.stepBtn} onPress={() => stepBy(5)}>
              <Text style={styles.btnText}>+5%</Text>
            </Pressable>
          </View>

          <View style={styles.presetsRow}>
            {PRESETS.map((preset) => (
              <Pressable
                key={preset}
                style={[styles.presetBtn, level === preset && styles.presetActive]}
                onPress={() => {
                  latestLevelRef.current = preset;
                  setLevel(preset);
                  onSelectLevel(preset);
                }}
              >
                <Text style={styles.presetText}>{preset}%</Text>
              </Pressable>
            ))}
          </View>

          <Pressable style={styles.doneBtn} onPress={onClose}>
            <Text style={styles.doneText}>Done</Text>
          </Pressable>
        </Pressable>
      </Pressable>
    </Modal>
  );
}

const styles = StyleSheet.create({
  backdrop: {
    flex: 1,
    backgroundColor: 'rgba(0,0,0,0.68)',
    alignItems: 'center',
    justifyContent: 'center',
    padding: theme.spacing.xl,
  },
  card: {
    width: '100%',
    maxWidth: 360,
    backgroundColor: theme.colors.panel,
    borderRadius: theme.radius.xl,
    borderWidth: 1,
    borderColor: theme.colors.border,
    padding: theme.spacing.xl,
    alignItems: 'center',
    gap: theme.spacing.md,
  },
  title: {
    color: theme.colors.text,
    fontSize: 18,
    fontWeight: '700',
  },
  percent: {
    color: theme.colors.accent,
    fontSize: 32,
    fontWeight: '800',
  },
  track: {
    width: '100%',
    height: 28,
    borderRadius: theme.radius.pill,
    backgroundColor: theme.colors.bezel,
    borderWidth: 1,
    borderColor: theme.colors.border,
    overflow: 'hidden',
    justifyContent: 'center',
  },
  fill: {
    height: '100%',
    backgroundColor: theme.colors.accent,
  },
  row: {
    flexDirection: 'row',
    gap: theme.spacing.md,
    width: '100%',
  },
  stepBtn: {
    flex: 1,
    backgroundColor: theme.colors.raised,
    borderRadius: theme.radius.sm,
    borderWidth: 1,
    borderColor: theme.colors.border,
    paddingVertical: 10,
    alignItems: 'center',
  },
  btnText: {
    color: theme.colors.text,
    fontWeight: '700',
    fontSize: 14,
  },
  presetsRow: {
    flexDirection: 'row',
    gap: theme.spacing.xs,
    width: '100%',
    justifyContent: 'space-between',
  },
  presetBtn: {
    flex: 1,
    backgroundColor: theme.colors.raised,
    borderRadius: theme.radius.sm,
    paddingVertical: 8,
    alignItems: 'center',
  },
  presetActive: {
    backgroundColor: theme.colors.accent,
  },
  presetText: {
    color: theme.colors.text,
    fontSize: 12,
    fontWeight: '600',
  },
  doneBtn: {
    width: '100%',
    backgroundColor: theme.colors.accent,
    borderRadius: theme.radius.md,
    paddingVertical: 12,
    alignItems: 'center',
    marginTop: theme.spacing.xs,
  },
  doneText: {
    color: '#FFFFFF',
    fontWeight: '700',
    fontSize: 15,
  },
});
