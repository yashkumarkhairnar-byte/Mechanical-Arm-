#include <Servo.h>

// Create servo objects
Servo servo1;  // Thumb-Index gesture
Servo servo2;  // Thumb-Middle gesture  
Servo servo3;  // Thumb-Ring gesture

// Define servo pins
#define SERVO_1_PIN 9   // PWM pin for servo 1
#define SERVO_2_PIN 10  // PWM pin for servo 2
#define SERVO_3_PIN 11  // PWM pin for servo 3

// Variables to store current servo angles
int servo1_angle = 0;   // Initial position 0°
int servo2_angle = 180; // Initial position 180°
int servo3_angle = 0;   // Initial position 0°

void setup() {
  // Initialize Serial communication
  Serial.begin(9600);
  while (!Serial) {
    ; // Wait for serial port to connect
  }
  Serial.println("3-Servo Hand Gesture Controller Started");
  
  // Attach servos to pins
  servo1.attach(SERVO_1_PIN);
  servo2.attach(SERVO_2_PIN);
  servo3.attach(SERVO_3_PIN);
  
  // Small delay for servos to initialize
  delay(500);
  
  // Set servos to initial positions
  Serial.println("Moving servos to initial positions...");
  servo1.write(servo1_angle);  // Servo 1: 0°
  delay(200);
  servo2.write(servo2_angle);  // Servo 2: 180°
  delay(200);
  servo3.write(servo3_angle);  // Servo 3: 0°
  delay(200);
  
  Serial.println("Servos initialized to starting positions:");
  Serial.print("Servo 1 (Pin ");
  Serial.print(SERVO_1_PIN);
  Serial.print("): ");
  Serial.print(servo1_angle);
  Serial.println("°");
  
  Serial.print("Servo 2 (Pin ");
  Serial.print(SERVO_2_PIN);
  Serial.print("): ");
  Serial.print(servo2_angle);
  Serial.println("°");
  
  Serial.print("Servo 3 (Pin ");
  Serial.print(SERVO_3_PIN);
  Serial.print("): ");
  Serial.print(servo3_angle);
  Serial.println("°");
  
  Serial.println("Ready for Python commands");
  Serial.println("Waiting for hand gesture data...");
}

void loop() {
  // Check if data is available from Python script
  if (Serial.available()) {
    String data = Serial.readStringUntil('\n');
    data.trim(); // Remove any whitespace
    
    // Parse the comma-separated values
    int angles[3] = {0, 180, 0}; // Default values
    int index = 0;
    
    // Split string by commas
    int start = 0;
    int comma_pos = 0;
    
    while (comma_pos != -1 && index < 3) {
      comma_pos = data.indexOf(',', start);
      String angle_str;
      
      if (comma_pos != -1) {
        angle_str = data.substring(start, comma_pos);
      } else {
        angle_str = data.substring(start);
      }
      
      angles[index] = angle_str.toInt();
      start = comma_pos + 1;
      index++;
    }
    
    // Validate and apply angles if we received 3 values
    if (index == 3) {
      // Constrain angles to valid servo range
      servo1_angle = constrain(angles[0], 0, 180);
      servo2_angle = constrain(angles[1], 0, 180);
      servo3_angle = constrain(angles[2], 0, 180);
      
      // Set servo positions
      servo1.write(servo1_angle);
      servo2.write(servo2_angle);
      servo3.write(servo3_angle);
      
      // Debug output (comment out for faster operation)
      Serial.print("Servos: ");
      Serial.print(servo1_angle);
      Serial.print("°, ");
      Serial.print(servo2_angle);
      Serial.print("°, ");
      Serial.print(servo3_angle);
      Serial.println("°");
      
    } else {
      Serial.println("Error: Expected format 'angle1,angle2,angle3'");
    }
  }
  
  // Small delay for stability
  delay(15);
}

// Optional function to test servos (call in setup() if needed)
void testServos() {
  Serial.println("Testing servos...");
  
  // Test all servos sweep
  for (int angle = 0; angle <= 180; angle += 10) {
    servo1.write(angle);
    servo2.write(180 - angle); // Reverse for servo 2
    servo3.write(angle);
    delay(100);
  }
  
  // Return to initial positions
  servo1.write(0);
  servo2.write(180);
  servo3.write(0);
  delay(500);
  
  Serial.println("Test complete.");
}