import cv2
import mediapipe as mp
import serial
import time
import math
import numpy as np
from collections import deque


class HandServoController:
    def __init__(self, port='COM10', baudrate=9600, smoothing_window=5):
        """
        Initialize the Hand Servo Controller for 3 servos with PCA9685

        Args:
            port: Arduino serial port
            baudrate: Serial communication speed
            smoothing_window: Number of frames for angle smoothing
        """
        # Initialize MediaPipe Hand Detection
        self.mp_hands = mp.solutions.hands
        self.hands = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=1,
            min_detection_confidence=0.8,
            min_tracking_confidence=0.5
        )
        self.mp_draw = mp.solutions.drawing_utils

        # Serial connection with error handling
        try:
            self.arduino = serial.Serial(port=port, baudrate=baudrate, timeout=2)
            time.sleep(2)  # Allow time for Arduino connection
            print(f"Connected to Arduino on {port}")
        except Exception as e:
            print(f"Failed to connect to Arduino: {e}")
            self.arduino = None

        # Initialize servo parameters
        # Servo 1: starts at 0°, increases with thumb-index distance
        # Servo 2: starts at 180°, decreases with thumb-middle distance
        # Servo 3: starts at 0°, increases with thumb-ring distance
        self.initial_angles = [0, 180, 0]
        self.current_angles = self.initial_angles.copy()
        self.target_angles = self.initial_angles.copy()

        self.min_angle = 0
        self.max_angle = 180

        # Smoothing buffers for each servo
        self.angle_buffers = [deque(maxlen=smoothing_window) for _ in range(3)]

        # Calibration parameters for each servo
        self.distance_multipliers = [300, 300, 300]  # Adjust sensitivity for each servo
        self.dead_zone = 3  # Degrees - prevent micro-movements

        # Gesture names
        self.gesture_names = [
            "Thumb-Index (Servo 1)",
            "Thumb-Middle (Servo 2)",
            "Thumb-Ring (Servo 3)"
        ]

    def calculate_distance_3d(self, landmark1, landmark2):
        """Calculate 3D distance between two landmarks"""
        return math.sqrt(
            (landmark2.x - landmark1.x) ** 2 +
            (landmark2.y - landmark1.y) ** 2 +
            (landmark2.z - landmark1.z) ** 2
        )

    def distance_to_angle(self, distance, servo_index):
        """Convert distance to servo angle based on servo configuration"""
        # Normalize distance (typical range is 0.02 to 0.15)
        normalized_distance = max(0, min(1, (distance - 0.02) / 0.13))

        if servo_index == 0:  # Servo 1: 0° to 180° (increases with distance)
            angle = int(normalized_distance * 180)
        elif servo_index == 1:  # Servo 2: 180° to 0° (decreases with distance)
            angle = int(180 - (normalized_distance * 180))
        else:  # Servo 3: 0° to 180° (increases with distance)
            angle = int(normalized_distance * 180)

        return max(0, min(180, angle))

    def smooth_angle_buffer(self, servo_index, new_angle):
        """Apply smoothing using moving average"""
        self.angle_buffers[servo_index].append(new_angle)
        if len(self.angle_buffers[servo_index]) > 0:
            return int(np.mean(self.angle_buffers[servo_index]))
        return new_angle

    def smooth_movement(self, current_angle, target_angle, max_step=5):
        """Smoothly adjust angle with dead zone"""
        diff = target_angle - current_angle

        # Apply dead zone to prevent jitter
        if abs(diff) < self.dead_zone:
            return current_angle

        # Limit step size
        if abs(diff) > max_step:
            step = max_step if diff > 0 else -max_step
        else:
            step = diff

        new_angle = current_angle + step
        return max(self.min_angle, min(self.max_angle, new_angle))

    def send_to_arduino(self, angles):
        """Send angle data to Arduino with error handling"""
        if self.arduino is None:
            return False

        try:
            angle_data = f"{angles[0]},{angles[1]},{angles[2]}\n"
            self.arduino.write(angle_data.encode())
            return True
        except Exception as e:
            print(f"Error sending data to Arduino: {e}")
            return False

    def process_hand_landmarks(self, hand_landmarks):
        """Process hand landmarks and calculate servo angles"""
        # Get key landmarks
        landmarks = {
            'thumb_tip': hand_landmarks.landmark[self.mp_hands.HandLandmark.THUMB_TIP],
            'index_tip': hand_landmarks.landmark[self.mp_hands.HandLandmark.INDEX_FINGER_TIP],
            'middle_tip': hand_landmarks.landmark[self.mp_hands.HandLandmark.MIDDLE_FINGER_TIP],
            'ring_tip': hand_landmarks.landmark[self.mp_hands.HandLandmark.RING_FINGER_TIP]
        }

        # Calculate distances for the three gestures
        distances = [
            self.calculate_distance_3d(landmarks['thumb_tip'], landmarks['index_tip']),  # Servo 1
            self.calculate_distance_3d(landmarks['thumb_tip'], landmarks['middle_tip']),  # Servo 2
            self.calculate_distance_3d(landmarks['thumb_tip'], landmarks['ring_tip'])  # Servo 3
        ]

        # Convert to angles based on servo configuration and apply smoothing
        raw_angles = [self.distance_to_angle(distances[i], i) for i in range(3)]
        smoothed_angles = [
            self.smooth_angle_buffer(i, raw_angles[i]) for i in range(3)
        ]

        return smoothed_angles, distances

    def draw_info(self, frame, angles, distances=None):
        """Draw servo information on frame"""
        # Draw background for text
        overlay = frame.copy()
        cv2.rectangle(overlay, (10, 10), (400, 180), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.7, frame, 0.3, 0, frame)

        # Draw servo angles and gestures
        for i in range(3):
            y_pos = 40 + i * 35

            # Color coding based on servo initial position
            if i == 1:  # Servo 2 (decreases from 180°)
                color = (0, 255, 0) if angles[i] < 150 else (0, 255, 255)
            else:  # Servo 1 & 3 (increase from 0°)
                color = (0, 255, 0) if angles[i] > 30 else (0, 255, 255)

            # Draw servo info
            cv2.putText(frame, f"Servo {i + 1}: {angles[i]:3d}°",
                        (20, y_pos), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

            # Draw gesture name
            cv2.putText(frame, self.gesture_names[i],
                        (20, y_pos + 15), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (200, 200, 200), 1)

            # Draw angle bar
            if i == 1:  # Servo 2 - reverse bar (starts full)
                bar_width = int((180 - angles[i]) * 1.2)
            else:  # Servo 1 & 3 - normal bar
                bar_width = int(angles[i] * 1.2)

            cv2.rectangle(frame, (220, y_pos - 8), (220 + bar_width, y_pos - 3), color, -1)
            cv2.rectangle(frame, (220, y_pos - 8), (220 + 216, y_pos - 3), (100, 100, 100), 1)  # Border

            # Draw distance if available
            if distances:
                cv2.putText(frame, f"Dist: {distances[i]:.3f}",
                            (220, y_pos + 15), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (150, 150, 150), 1)

        # Add instructions
        cv2.putText(frame, "Press 'q' to quit, 'r' to reset",
                    (20, frame.shape[0] - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

        # Add servo initial positions info
        cv2.putText(frame, "Initial: S1=0°, S2=180°, S3=0°",
                    (20, frame.shape[0] - 40), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (200, 200, 200), 1)

    def reset_servos(self):
        """Reset all servos to initial positions"""
        self.current_angles = self.initial_angles.copy()
        self.target_angles = self.initial_angles.copy()
        for buffer in self.angle_buffers:
            buffer.clear()
        print("Servos reset to initial positions: [0°, 180°, 0°]")

    def draw_hand_connections(self, frame, hand_landmarks):
        """Draw specific connections for the gestures being tracked"""
        # Draw normal hand landmarks
        self.mp_draw.draw_landmarks(frame, hand_landmarks, self.mp_hands.HAND_CONNECTIONS)

        # Get landmark positions
        h, w, _ = frame.shape
        thumb_tip = hand_landmarks.landmark[self.mp_hands.HandLandmark.THUMB_TIP]
        index_tip = hand_landmarks.landmark[self.mp_hands.HandLandmark.INDEX_FINGER_TIP]
        middle_tip = hand_landmarks.landmark[self.mp_hands.HandLandmark.MIDDLE_FINGER_TIP]
        ring_tip = hand_landmarks.landmark[self.mp_hands.HandLandmark.RING_FINGER_TIP]

        # Convert to pixel coordinates
        thumb_pos = (int(thumb_tip.x * w), int(thumb_tip.y * h))
        index_pos = (int(index_tip.x * w), int(index_tip.y * h))
        middle_pos = (int(middle_tip.x * w), int(middle_tip.y * h))
        ring_pos = (int(ring_tip.x * w), int(ring_tip.y * h))

        # Draw gesture lines with different colors
        cv2.line(frame, thumb_pos, index_pos, (0, 255, 0), 3)  # Green for Servo 1
        cv2.line(frame, thumb_pos, middle_pos, (255, 0, 0), 3)  # Blue for Servo 2
        cv2.line(frame, thumb_pos, ring_pos, (0, 0, 255), 3)  # Red for Servo 3

        # Draw fingertip circles
        cv2.circle(frame, thumb_pos, 8, (255, 255, 255), -1)
        cv2.circle(frame, index_pos, 6, (0, 255, 0), -1)
        cv2.circle(frame, middle_pos, 6, (255, 0, 0), -1)
        cv2.circle(frame, ring_pos, 6, (0, 0, 255), -1)

    def run(self):
        """Main execution loop"""
        cap = cv2.VideoCapture(0)

        # Set camera properties for better performance
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        cap.set(cv2.CAP_PROP_FPS, 30)

        print("3-Servo Hand Gesture Controller Started")
        print("Gestures:")
        print("- Thumb-Index: Controls Servo 1 (0° to 180°)")
        print("- Thumb-Middle: Controls Servo 2 (180° to 0°)")
        print("- Thumb-Ring: Controls Servo 3 (0° to 180°)")
        print("Press 'q' to quit, 'r' to reset servos")

        # Send initial positions to Arduino
        if self.send_to_arduino(self.current_angles):
            print(f"Initial positions sent: {self.current_angles}")

        try:
            while True:
                success, frame = cap.read()
                if not success:
                    print("Error: Unable to access camera.")
                    break

                # Flip frame for mirrored view and convert to RGB
                frame = cv2.flip(frame, 1)
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

                # Process frame with MediaPipe
                result = self.hands.process(rgb_frame)

                if result.multi_hand_landmarks:
                    for hand_landmarks in result.multi_hand_landmarks:
                        # Draw hand landmarks with gesture connections
                        self.draw_hand_connections(frame, hand_landmarks)

                        # Process landmarks and get target angles
                        target_angles, distances = self.process_hand_landmarks(hand_landmarks)

                        # Smooth movement towards target
                        self.current_angles = [
                            self.smooth_movement(self.current_angles[i], target_angles[i])
                            for i in range(3)
                        ]

                        # Send to Arduino
                        if self.send_to_arduino(self.current_angles):
                            pass  # Success

                        # Draw information
                        self.draw_info(frame, self.current_angles, distances)

                        # Add hand detection indicator
                        cv2.circle(frame, (frame.shape[1] - 30, 30), 10, (0, 255, 0), -1)
                        cv2.putText(frame, "HAND DETECTED",
                                    (frame.shape[1] - 150, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
                else:
                    # No hand detected - show current angles only
                    self.draw_info(frame, self.current_angles)
                    cv2.circle(frame, (frame.shape[1] - 30, 30), 10, (0, 0, 255), -1)
                    cv2.putText(frame, "NO HAND",
                                (frame.shape[1] - 80, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1)

                # Show video feed
                cv2.imshow("3-Servo Hand Gesture Control", frame)

                # Handle key presses
                key = cv2.waitKey(1) & 0xFF
                if key == ord('q'):
                    break
                elif key == ord('r'):
                    self.reset_servos()
                    if self.send_to_arduino(self.current_angles):
                        print(f"Reset positions sent: {self.current_angles}")

                # Small delay for stability
                time.sleep(0.02)

        except KeyboardInterrupt:
            print("\nInterrupted by user")

        finally:
            self.cleanup()

    def cleanup(self):
        """Clean up resources"""
        print("Cleaning up...")
        try:
            cap.release()
        except:
            pass
        cv2.destroyAllWindows()
        if self.arduino:
            self.arduino.close()
        print("Cleanup complete")


if __name__ == "__main__":
    # Adjust COM port as needed
    controller = HandServoController(port='COM10', baudrate=9600)
    controller.run()