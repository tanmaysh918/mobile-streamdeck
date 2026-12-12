import React, { useMemo, useRef } from 'react';
import { Animated, PanResponder, StyleSheet, View, useWindowDimensions } from 'react-native';

import type { ButtonConfig, PageConfig, StateUpdateMessage } from '../../../shared/protocol';
import { DeckButton } from './DeckButton';

interface DeckGridProps {
  page: PageConfig;
  canSwipeHorizontal?: boolean;
  canSwipeVertical?: boolean;
  buttonStates: Record<string, StateUpdateMessage['state']>;
  appIcons: Record<string, string>;
  runningAppIds?: Record<string, boolean>;
  disabled: boolean;
  flashingErrorButtonId: string | null;
  flashingSuccessButtonId: string | null;
  onPressButton: (button: ButtonConfig) => void;
  onLongPressButton: (button: ButtonConfig) => void;
  onSetVolumeLevel?: (button: ButtonConfig, level: number) => void;
  onSwipePage?: (direction: 'prev' | 'next') => void;
  onSwipeProfile?: (direction: 'prev' | 'next') => void;
}

interface PlacedItem {
  key: string;
  button?: ButtonConfig;
  left: number;
  top: number;
  width: number;
  height: number;
}

function rubberBand(offset: number, maxStretch: number, coeff = 0.72): number {
  const abs = Math.abs(offset);
  if (abs === 0) return 0;
  const sign = offset < 0 ? -1 : 1;
  return sign * (1 - 1 / ((abs * coeff) / maxStretch + 1)) * maxStretch;
}

export function DeckGrid({
  page,
  canSwipeHorizontal = false,
  canSwipeVertical = false,
  buttonStates,
  appIcons,
  runningAppIds,
  disabled,
  flashingErrorButtonId,
  flashingSuccessButtonId,
  onPressButton,
  onLongPressButton,
  onSetVolumeLevel,
  onSwipePage,
  onSwipeProfile,
}: DeckGridProps) {
  const { width, height } = useWindowDimensions();

  const translateX = useRef(new Animated.Value(0)).current;
  const translateY = useRef(new Animated.Value(0)).current;
  const opacity = useRef(new Animated.Value(1)).current;
  const scale = useRef(new Animated.Value(1)).current;
  const lockedAxisRef = useRef<'x' | 'y' | null>(null);

  // Landscape-restricted layout: always preserve page.rows x page.cols
  const displayCols = page.cols;
  const displayRows = page.rows;

  const gap = displayRows >= 5 ? 8 : 12;
  const availableWidth = Math.max(200, width - 24);
  const availableHeight = Math.max(160, height - 16);

  const maxTileW = Math.floor((availableWidth - gap * (displayCols - 1)) / displayCols);
  const maxTileH = Math.floor((availableHeight - gap * (displayRows - 1)) / displayRows);
  // 1x1 unit is strictly square (1:1); multi-slot widgets span cleanly across gaps
  const tileSize = Math.max(40, Math.min(maxTileW, maxTileH));
  const gridWidth = displayCols * tileSize + (displayCols - 1) * gap;
  const gridHeight = displayRows * tileSize + (displayRows - 1) * gap;

  const placedItems = useMemo(() => {
    const items: PlacedItem[] = [];
    const occupied = new Set<string>();

    for (const btn of page.buttons) {
      const r = btn.position.row;
      const c = btn.position.col;
      if (r < 0 || c < 0 || r >= displayRows || c >= displayCols) continue;

      const rowSpan = Math.min(displayRows - r, Math.max(1, btn.position.rowSpan ?? 1));
      const colSpan = Math.min(displayCols - c, Math.max(1, btn.position.colSpan ?? 1));

      for (let rr = r; rr < r + rowSpan; rr += 1) {
        for (let cc = c; cc < c + colSpan; cc += 1) {
          occupied.add(`${rr}:${cc}`);
        }
      }

      items.push({
        key: btn.id,
        button: btn,
        left: c * (tileSize + gap),
        top: r * (tileSize + gap),
        width: colSpan * tileSize + (colSpan - 1) * gap,
        height: rowSpan * tileSize + (rowSpan - 1) * gap,
      });
    }

    for (let r = 0; r < displayRows; r += 1) {
      for (let c = 0; c < displayCols; c += 1) {
        if (occupied.has(`${r}:${c}`)) continue;
        items.push({
          key: `empty-${r}-${c}`,
          left: c * (tileSize + gap),
          top: r * (tileSize + gap),
          width: tileSize,
          height: tileSize,
        });
      }
    }
    return items;
  }, [page.buttons, displayRows, displayCols, tileSize, gap]);

  const springBack = () => {
    Animated.parallel([
      Animated.spring(translateX, {
        toValue: 0,
        damping: 14,
        stiffness: 340,
        mass: 0.55,
        useNativeDriver: true,
      }),
      Animated.spring(translateY, {
        toValue: 0,
        damping: 14,
        stiffness: 340,
        mass: 0.55,
        useNativeDriver: true,
      }),
      Animated.timing(opacity, {
        toValue: 1,
        duration: 110,
        useNativeDriver: true,
      }),
      Animated.spring(scale, {
        toValue: 1,
        damping: 14,
        stiffness: 340,
        mass: 0.55,
        useNativeDriver: true,
      }),
    ]).start();
  };

  const runSlideTransition = (
    axis: 'x' | 'y',
    direction: 'prev' | 'next',
    commit: () => void
  ) => {
    const enterOffset = axis === 'x' ? Math.min(width * 0.24, 150) : Math.min(height * 0.26, 104);
    const activeCoord = axis === 'x' ? translateX : translateY;
    const otherCoord = axis === 'x' ? translateY : translateX;

    // Commit immediately on release, then elastic rubber-band settle
    commit();
    otherCoord.setValue(0);
    activeCoord.setValue(direction === 'next' ? enterOffset : -enterOffset);
    opacity.setValue(0.4);
    scale.setValue(0.96);

    Animated.parallel([
      Animated.spring(activeCoord, {
        toValue: 0,
        damping: 16,
        stiffness: 320,
        mass: 0.6,
        useNativeDriver: true,
      }),
      Animated.timing(opacity, {
        toValue: 1,
        duration: 130,
        useNativeDriver: true,
      }),
      Animated.spring(scale, {
        toValue: 1,
        damping: 16,
        stiffness: 320,
        mass: 0.6,
        useNativeDriver: true,
      }),
    ]).start();
  };

  const swipeResponder = useMemo(
    () =>
      PanResponder.create({
        onMoveShouldSetPanResponder: (_evt, gs) =>
          (Boolean(onSwipePage) && Math.abs(gs.dx) > 20) ||
          (Boolean(onSwipeProfile) && Math.abs(gs.dy) > 20),
        onPanResponderGrant: () => {
          lockedAxisRef.current = null;
        },
        onPanResponderMove: (_evt, gs) => {
          if (!lockedAxisRef.current) {
            if (Math.abs(gs.dx) >= Math.abs(gs.dy) && Math.abs(gs.dx) > 14) {
              lockedAxisRef.current = 'x';
            } else if (Math.abs(gs.dy) > Math.abs(gs.dx) && Math.abs(gs.dy) > 14) {
              lockedAxisRef.current = 'y';
            }
          }

          if (lockedAxisRef.current === 'x') {
            const dx = canSwipeHorizontal
              ? rubberBand(gs.dx, width * 0.38, 0.85)
              : rubberBand(gs.dx, 44, 0.45);
            translateX.setValue(dx);
            translateY.setValue(0);
            if (canSwipeHorizontal) {
              opacity.setValue(Math.max(0.5, 1 - Math.abs(dx) / (width * 0.65)));
              scale.setValue(Math.max(0.965, 1 - Math.abs(dx) / (width * 3.5)));
            } else {
              scale.setValue(Math.max(0.975, 1 - Math.abs(dx) / 900));
            }
          } else if (lockedAxisRef.current === 'y') {
            const dy = canSwipeVertical
              ? rubberBand(gs.dy, height * 0.42, 0.85)
              : rubberBand(gs.dy, 40, 0.45);
            translateY.setValue(dy);
            translateX.setValue(0);
            if (canSwipeVertical) {
              opacity.setValue(Math.max(0.5, 1 - Math.abs(dy) / (height * 0.7)));
              scale.setValue(Math.max(0.965, 1 - Math.abs(dy) / (height * 3.5)));
            } else {
              scale.setValue(Math.max(0.975, 1 - Math.abs(dy) / 800));
            }
          }
        },
        onPanResponderRelease: (_evt, gs) => {
          const axis = lockedAxisRef.current ?? (Math.abs(gs.dx) >= Math.abs(gs.dy) ? 'x' : 'y');
          lockedAxisRef.current = null;
          const absX = Math.abs(gs.dx);
          const absY = Math.abs(gs.dy);
          const minXDist = Math.min(88, width * 0.14);
          const minYDist = Math.min(72, height * 0.18);

          if (
            axis === 'x' &&
            canSwipeHorizontal &&
            onSwipePage &&
            (absX >= minXDist || (absX >= 44 && Math.abs(gs.vx) >= 0.75))
          ) {
            const dir = gs.dx < 0 ? 'next' : 'prev';
            runSlideTransition('x', dir, () => onSwipePage(dir));
            return;
          }
          if (
            axis === 'y' &&
            canSwipeVertical &&
            onSwipeProfile &&
            (absY >= minYDist || (absY >= 38 && Math.abs(gs.vy) >= 0.75))
          ) {
            const dir = gs.dy < 0 ? 'next' : 'prev';
            runSlideTransition('y', dir, () => onSwipeProfile(dir));
            return;
          }
          springBack();
        },
        onPanResponderTerminate: () => {
          lockedAxisRef.current = null;
          springBack();
        },
      }),
    [
      onSwipePage,
      onSwipeProfile,
      canSwipeHorizontal,
      canSwipeVertical,
      width,
      height,
      translateX,
      translateY,
      opacity,
      scale,
    ]
  );

  return (
    <View style={styles.wrapper} {...swipeResponder.panHandlers}>
      <Animated.View
        style={{
          width: gridWidth,
          height: gridHeight,
          position: 'relative',
          opacity,
          transform: [{ translateX }, { translateY }, { scale }],
        }}
      >
        {placedItems.map((item) => {
          const btn = item.button;
          const appId =
            btn?.action.type === 'switch_app' ? String(btn.action.params.appId ?? '') : '';
          const appName =
            btn?.action.type === 'switch_app' ? String(btn.action.params.name ?? '') : '';
          const resolvedAppIcon = appId
            ? appIcons[appId] ?? appIcons[appId.toLowerCase()]
            : undefined;
          const btnState = btn ? buttonStates[btn.id] : undefined;
          const isAppRunning =
            btn?.action.type !== 'switch_app'
              ? undefined
              : typeof btnState?.running === 'boolean'
                ? btnState.running
                : runningAppIds
                  ? Boolean(
                      (appId && runningAppIds[appId.toLowerCase()]) ||
                        (appName && runningAppIds[appName.toLowerCase()])
                    )
                  : undefined;

          return (
            <View
              key={item.key}
              style={{
                position: 'absolute',
                left: item.left,
                top: item.top,
                width: item.width,
                height: item.height,
              }}
            >
              <DeckButton
                button={btn}
                buttonState={btnState}
                appIconUri={resolvedAppIcon}
                isAppRunning={isAppRunning}
                width={item.width}
                height={item.height}
                disabled={disabled}
                isFlashingError={btn !== undefined && flashingErrorButtonId === btn.id}
                isFlashingSuccess={btn !== undefined && flashingSuccessButtonId === btn.id}
                onPress={onPressButton}
                onLongPress={onLongPressButton}
                onSetVolumeLevel={onSetVolumeLevel}
              />
            </View>
          );
        })}
      </Animated.View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrapper: {
    flex: 1,
    width: '100%',
    alignItems: 'center',
    justifyContent: 'center',
    overflow: 'hidden',
  },
});
