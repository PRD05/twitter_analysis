"""
Human behavior simulation to avoid bot detection
"""
import random
import time
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.keys import Keys


class HumanBehavior:
    """Simulates human-like behavior for web automation"""
    
    @staticmethod
    def random_delay(min_seconds=1, max_seconds=3):
        """Random delay between actions"""
        delay = random.uniform(min_seconds, max_seconds)
        time.sleep(delay)
    
    @staticmethod
    def human_type(element, text, driver):
        """Types text in a human-like manner with random delays"""
        element.clear()
        for char in text:
            element.send_keys(char)
            # Random delay between keystrokes (50-150ms)
            time.sleep(random.uniform(0.05, 0.15))
            # Occasionally add a longer pause (simulating thinking)
            if random.random() < 0.1:  # 10% chance
                time.sleep(random.uniform(0.2, 0.5))
    
    @staticmethod
    def random_mouse_movement(driver):
        """Moves mouse randomly to simulate human activity"""
        try:
            actions = ActionChains(driver)
            # Get window size
            window_size = driver.get_window_size()
            width = window_size['width']
            height = window_size['height']
            
            # Random mouse movements
            for _ in range(random.randint(1, 3)):
                x_offset = random.randint(-100, 100)
                y_offset = random.randint(-100, 100)
                actions.move_by_offset(x_offset, y_offset)
                actions.perform()
                time.sleep(random.uniform(0.1, 0.3))
            
            # Reset mouse position
            actions.move_by_offset(-x_offset, -y_offset)
            actions.perform()
        except Exception:
            # Ignore errors in mouse movement
            pass
    
    @staticmethod
    def random_scroll(driver, scroll_amount=None):
        """Random scrolling to simulate reading behavior"""
        try:
            if scroll_amount is None:
                scroll_amount = random.randint(200, 800)
            
            driver.execute_script(f"window.scrollBy(0, {scroll_amount});")
            time.sleep(random.uniform(0.5, 1.5))
        except Exception:
            pass
    
    @staticmethod
    def simulate_reading(driver, min_seconds=2, max_seconds=5):
        """Simulates reading time with occasional scrolling"""
        reading_time = random.uniform(min_seconds, max_seconds)
        elapsed = 0
        
        while elapsed < reading_time:
            # Random scroll during reading
            if random.random() < 0.3:  # 30% chance to scroll
                HumanBehavior.random_scroll(driver)
            
            time.sleep(random.uniform(0.5, 1.0))
            elapsed += 1
    
    @staticmethod
    def random_wait_before_action(min_seconds=0.5, max_seconds=2):
        """Random wait before performing an action"""
        time.sleep(random.uniform(min_seconds, max_seconds))
    
    @staticmethod
    def simulate_typing_mistake_and_correction(element, text, driver):
        """Occasionally simulates typing mistakes and corrections"""
        if random.random() < 0.1:  # 10% chance of making a "mistake"
            # Type a wrong character
            wrong_char = random.choice('abcdefghijklmnopqrstuvwxyz')
            element.send_keys(wrong_char)
            time.sleep(random.uniform(0.1, 0.3))
            # Delete it
            element.send_keys(Keys.BACKSPACE)
            time.sleep(random.uniform(0.1, 0.2))
        
        # Continue with normal typing
        HumanBehavior.human_type(element, text, driver)

