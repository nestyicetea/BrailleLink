import React, { useEffect, useMemo } from "react";
import {
  Dimensions,
  Modal,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from "react-native";
import { Ionicons } from "@expo/vector-icons";
import {
  Gesture,
  GestureDetector,
  GestureHandlerRootView,
} from "react-native-gesture-handler";
import Animated, {
  useAnimatedStyle,
  useSharedValue,
} from "react-native-reanimated";

const { width, height } = Dimensions.get("window");

interface ZoomableImageModalProps {
  imageUri: string | null;
  onClose: () => void;
}

export default function ZoomableImageModal({
  imageUri,
  onClose,
}: ZoomableImageModalProps) {
  const scale = useSharedValue(1);
  const savedScale = useSharedValue(1);
  const translateX = useSharedValue(0);
  const translateY = useSharedValue(0);
  const panStartX = useSharedValue(0);
  const panStartY = useSharedValue(0);

  const resetZoom = () => {
    scale.value = 1;
    savedScale.value = 1;
    translateX.value = 0;
    translateY.value = 0;
    panStartX.value = 0;
    panStartY.value = 0;
  };

  useEffect(() => {
    if (!imageUri) return;
    scale.value = 1;
    savedScale.value = 1;
    translateX.value = 0;
    translateY.value = 0;
    panStartX.value = 0;
    panStartY.value = 0;
  }, [
    imageUri,
    panStartX,
    panStartY,
    savedScale,
    scale,
    translateX,
    translateY,
  ]);

  const imageStyle = useAnimatedStyle(() => {
    const currentScale = scale.value;
    const currentTranslateX = translateX.value;
    const currentTranslateY = translateY.value;

    return {
      transform: [
        {
          matrix: [
            currentScale,
            0,
            0,
            0,
            0,
            currentScale,
            0,
            0,
            0,
            0,
            1,
            0,
            currentTranslateX,
            currentTranslateY,
            0,
            1,
          ],
        },
      ],
    };
  });

  const zoomGesture = useMemo(() => {
    const pinch = Gesture.Pinch()
      .onUpdate((event) => {
        const nextScale = Math.max(
          1,
          Math.min(5, savedScale.value * event.scale),
        );
        scale.value = nextScale;
        const maxTranslateX = (width * (nextScale - 1)) / 2;
        const maxTranslateY = (height * (nextScale - 1)) / 2;
        translateX.value = Math.max(
          -maxTranslateX,
          Math.min(maxTranslateX, translateX.value),
        );
        translateY.value = Math.max(
          -maxTranslateY,
          Math.min(maxTranslateY, translateY.value),
        );
      })
      .onEnd(() => {
        savedScale.value = scale.value;
        if (scale.value === 1) {
          translateX.value = 0;
          translateY.value = 0;
        }
      });

    const pan = Gesture.Pan()
      .onBegin(() => {
        panStartX.value = translateX.value;
        panStartY.value = translateY.value;
      })
      .onUpdate((event) => {
        if (scale.value <= 1) return;
        const maxTranslateX = (width * (scale.value - 1)) / 2;
        const maxTranslateY = (height * (scale.value - 1)) / 2;
        translateX.value = Math.max(
          -maxTranslateX,
          Math.min(maxTranslateX, panStartX.value + event.translationX),
        );
        translateY.value = Math.max(
          -maxTranslateY,
          Math.min(maxTranslateY, panStartY.value + event.translationY),
        );
      })
      .onEnd(() => {
        panStartX.value = translateX.value;
        panStartY.value = translateY.value;
      });

    return Gesture.Simultaneous(pinch, pan);
  }, [
    panStartX,
    panStartY,
    savedScale,
    scale,
    translateX,
    translateY,
  ]);

  return (
    <Modal
      visible={imageUri !== null}
      animationType="fade"
      onRequestClose={onClose}
    >
      <GestureHandlerRootView style={styles.container}>
        <View style={styles.header}>
          <TouchableOpacity
            style={styles.headerButton}
            onPress={onClose}
            accessibilityRole="button"
            accessibilityLabel="Close zoomed photo"
          >
            <Ionicons name="close" size={28} color="#fff" />
          </TouchableOpacity>
          <Text style={styles.title}>Photo preview</Text>
          <TouchableOpacity
            style={styles.headerButton}
            onPress={resetZoom}
            accessibilityRole="button"
            accessibilityLabel="Reset photo zoom"
          >
            <Ionicons name="refresh" size={22} color="#fff" />
          </TouchableOpacity>
        </View>
        <GestureDetector gesture={zoomGesture}>
          <Animated.View style={styles.imageViewport}>
            {imageUri ? (
              <Animated.Image
                source={{ uri: imageUri }}
                style={[styles.image, imageStyle]}
                resizeMode="contain"
                accessibilityLabel="Zoomed photo"
              />
            ) : null}
          </Animated.View>
        </GestureDetector>
        <Text style={styles.hint}>Pinch to zoom · drag to move</Text>
      </GestureHandlerRootView>
    </Modal>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: "#000",
  },
  header: {
    height: 56,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: 12,
  },
  headerButton: {
    width: 44,
    height: 44,
    alignItems: "center",
    justifyContent: "center",
  },
  title: {
    color: "#fff",
    fontSize: 16,
    fontWeight: "600",
  },
  imageViewport: {
    flex: 1,
    overflow: "hidden",
    alignItems: "center",
    justifyContent: "center",
  },
  image: {
    width: "100%",
    height: "100%",
  },
  hint: {
    paddingTop: 10,
    paddingBottom: 24,
    color: "#ccc",
    fontSize: 13,
    textAlign: "center",
  },
});
