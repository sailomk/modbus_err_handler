import logging
import serial.tools.list_ports
from pymodbus.client import ModbusSerialClient
from pymodbus import ExceptionResponse
#from pymodbus.pdu import ModbusExceptions
from pymodbus.exceptions import (
    ModbusException,
    ConnectionException,
    ModbusIOException,
    InvalidMessageReceivedException,
    NoSuchSlaveException,
    ParameterException,
    NotImplementedException
)
from typing import Optional, Union, List
import time


MODBUS_EXCEPTION_CODES = {
    1: "Illegal Function",
    2: "Illegal Data Address",
    3: "Illegal Data Value",
    4: "Server Device Failure",
    5: "Acknowledge",
    6: "Server Device Busy",
    8: "Memory Parity Error",
    10: "Gateway Path Unavailable",
    11: "Gateway Target Device Failed to Respond"
}

def get_exception_description(error_code):
    """Get human-readable description for Modbus exception code"""
    return MODBUS_EXCEPTION_CODES.get(error_code, f"Unknown Modbus Error (Code {error_code})")

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)
logging.getLogger("pymodbus").setLevel(logging.CRITICAL)

class ModbusExceptionHandler:
    """
    Complete Modbus exception handling class for SERIAL communication (RS-485/RS-232)
    Handles both Modbus Exception Codes (from device) and Python Exception Classes (from library)
    """
    
    def __init__(
        self,
        port: str = '/tmp/vmodem2',           # Serial port (e.g., COM6 on Windows, /dev/ttyUSB0 on Linux).   /tmp/vmodem2
        baudrate: int = 9600,          # Common baudrates: 9600, 19200, 38400, 57600, 115200
        bytesize: int = 8,              # Data bits: 7 or 8
        parity: str = 'N',               # Parity: 'N' (none), 'E' (even), 'O' (odd)
        stopbits: int = 1,               # Stop bits: 1 or 2
        timeout: int = 3,                 # Read timeout in seconds
        method: str = 'rtu'               # Modbus mode: 'rtu' or 'ascii'
    ):
        self.port = port
        self.baudrate = baudrate
        self.bytesize = bytesize
        self.parity = parity
        self.stopbits = stopbits
        self.timeout = timeout
        self.method = method
        self.client = None
        self.connected = False
        
    def list_available_ports(self):
        """Utility function to list all available serial ports"""
        logger.info("Available serial ports:")
        ports = serial.tools.list_ports.comports()
        for i, port in enumerate(ports):
            logger.info(f"  {i+1}. {port.device} - {port.description}")
        return ports
    
    def connect(self, retries: int = 1) -> bool:
        """
        Establish serial connection with retry mechanism
        Handles: ConnectionException, ModbusIOException
        """
        for attempt in range(retries):
            try:
                logger.info(f"Connecting to serial port {self.port} (Attempt {attempt + 1}/{retries})")
                logger.info(f"Settings: {self.baudrate} baud, {self.bytesize}{self.parity}{self.stopbits}, {self.method}")
                
                # Create Modbus Serial client
                self.client = ModbusSerialClient(
                    #method=self.method,
                    port=self.port,
                    baudrate=self.baudrate,
                    bytesize=self.bytesize,
                    parity=self.parity,
                    stopbits=self.stopbits,
                    timeout=self.timeout
                )
                
                if self.client.connect():
                    self.connected = True
                    logger.info(f"✅ Connected successfully to {self.port}")
                    logger.info(self.client.read_exception_status())  # Optional: Read exception status to verify communication
                    logger.info(self.client.comm_params)  # Optional: Clear exception status if needed
                    logger.info(self.client.connected)  # Optional: Read device info to verify communication                 
                    return True
                else:
                    logger.warning(f"❌  Port {self.port} exists but device did not respond.")  ## Handle_1 .. to handle port exists or not. , Setup parameters correctly or not. , Device powered on or not. , Wiring correct or not. , Slave ID correct or not.

                    '''''   
                    # Optional: Send a test read to verify communication
                    test_result = self.read_holding_registers(address=0, count=1, slave=1, silent=True)
                    if test_result is not None:
                        logger.info("✅ Communication test passed")
                    else:
                        logger.warning("⚠️ Connected but communication test failed - check slave ID and wiring")
                    
                    return True
                else:
                    logger.warning(f"⚠️ Connection failed (attempt {attempt + 1})")
                    #logger.warning("   💡 Check if device is powered on and COM port is correct")
            
                  '''''  
            except serial.SerialException as e:
                # THIS is where your [Errno 2] will now be caught!
                logger.error(f"❌ Custom Port Error: The port '{self.port}' was not found or is busy.")
                logger.error(f"   Details: {e}")
                # We break or return here because retrying won't fix a missing port
                return False
        
            except ConnectionException as e:  #	ปัญหาการเชื่อมต่อ เช่น ต่อกับอุปกรณ์ไม่ได้, ขาดการเชื่อมต่อ
                logger.error(f"❌ Connection exception: {e}")
                logger.error(f"   💡 Check if COM{self.port[3:]} is available and not used by another program")
            except ModbusIOException as e:   #ปัญหา I/O เช่น สื่อสารไม่ได้, timeout, ถอดรหัสข้อมูลไม่ได้
                logger.error(f"❌ I/O error during connection: {e}")
                logger.error("   💡 Check serial port settings (baudrate, parity, etc.)")
            except ParameterException as e:  #	ปัญหาพารามิเตอร์ เช่น ค่าที่ส่งไปไม่ถูกต้อง
                logger.error(f"❌ Parameter error during connection: {e}")
                logger.error("   💡 Check parameter values (address, count, slave ID)")
            except NotImplementedException as e:  #	ฟีเจอร์ที่เรียกใช้ยังไม่ถูก implement ใน PyModbus
                logger.error(f"❌ Not implemented error: {e}")
                logger.error("   💡 Check if you're using the latest version of PyModbus")
            except NoSuchSlaveException as e:  #	ไม่มี slave ID ที่ระบุในเครือข่าย
                logger.error(f"❌ No such slave: {e}")
                logger.error(f"   💡 Check if slave ID {e.slave_id} exists and is correct")
            except InvalidMessageReceivedException as e:  #	ได้รับข้อความที่ไม่ถูกต้องหรือเสียหาย
                logger.error(f"❌ Invalid message received: {e}")
                logger.error("   💡 Check wiring, CRC, and for electrical interference")
            except ModbusException as e:  #	ข้อผิดพลาดทั่วไปของ Modbus ที่ไม่เข้ากับประเภทอื่น
                logger.error(f"❌ Modbus exception during connection: {e}")
            except Exception as e:
                logger.error(f"❌ Unexpected error during connection: {e}")
            
            if attempt < retries - 1:
                wait_time = 2 ** attempt  # Exponential backoff
                logger.info(f"Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
        
        self.connected = False
        return False
    
    def disconnect(self):
        """Safely disconnect from serial port"""
        try:
            if self.client and self.connected:
                self.client.close()
                self.connected = False
                logger.info(f"🔌 Disconnected from {self.port}")
        except Exception as e:
            logger.error(f"Error during disconnect: {e}")
    
    def read_holding_registers(
        self, 
        address: int, 
        count: int = 1, 
        slave: int = 1,
        retries: int = 2,
        silent: bool = False  # If True, don't log success messages (for testing)
    ) -> Optional[List[int]]:
        """
        Read holding registers with complete exception handling for serial communication
        
        Handles:
        - Python Exception Classes: ConnectionException, ModbusIOException, ParameterException
        - Modbus Exception Codes: Illegal Function, Illegal Address, etc.
        """
        
        # Validate parameters
        if not isinstance(address, int) or address < 0:
            if not silent:
                logger.error("❌ ParameterException: Address must be positive integer")
            return None
            
        if not isinstance(count, int) or count < 1 or count > 125:
            if not silent:
                logger.error("❌ ParameterException: Count must be 1-125")
            return None
        
        # Check connection
        if not self.connected or not self.client:
            if not silent:
                logger.error("❌ Not connected to serial port")
            return None
        
        for attempt in range(retries):
            try:
                if not silent:
                    logger.debug(f"Reading {count} register(s) at address {address} from slave {slave} (Attempt {attempt + 1})")
                
                # STEP 1: Send request (may raise Python exceptions)
                # For serial, we need to specify the slave/unit ID
                result = self.client.read_holding_registers(
                    address=address,
                    count=count,
                    slave=slave  # unit/slave ID is critical for serial multi-drop networks
                )
                
                # STEP 2: Check for Modbus Exception Codes from device
                if isinstance(result, ExceptionResponse):
                    error_code = result.exception_code
                    
                    # Use ModbusExceptions.decode() for automatic error description
                    #error_description = ModbusExceptions.decode(error_code)
                    error_description = get_exception_description(error_code)
                    
                    if not silent:
                        logger.error(f"❌ Device returned Modbus Exception Code {error_code}: {error_description}")
                    
                    # Detailed handling based on error code
                    if error_code == 1:  # Illegal Function
                        if not silent:
                            logger.error("   ⚠️ This function is not supported by the device")
                        
                    elif error_code == 2:  # Illegal Data Address
                        if not silent:
                            logger.error(f"   ⚠️ Address {address} does not exist on slave {slave}")
                            logger.error("   💡 Check device documentation for valid address range")
                        
                    elif error_code == 3:  # Illegal Data Value
                        if not silent:
                            logger.error(f"   ⚠️ Invalid value for address {address}")
                        
                    elif error_code == 4:  # Slave Device Failure
                        if not silent:
                            logger.error("   ⚠️ Device internal error - check device status")
                        
                    elif error_code == 6:  # Slave Device Busy
                        if not silent:
                            logger.error("   ⚠️ Device busy - retrying...")
                        time.sleep(1)
                        continue  # Retry
                        
                    elif error_code in [10, 11]:  # Gateway errors
                        if not silent:
                            logger.error("   ⚠️ Gateway/network error - check Modbus gateway")
                    
                    return None
                
                # STEP 3: Check for library errors
                elif result.isError():
                    if not silent:
                        logger.error(f"❌ Library error: {result}")
                    return None
                
                # STEP 4: Success - return register values
                else:
                    if not silent:
                        logger.info(f"✅ Successfully read {count} register(s) at address {address} from slave {slave}")
                    if hasattr(result, 'registers'):
                        return result.registers
                    else:
                        if not silent:
                            logger.error("❌ Unexpected response format - no registers attribute")
                        return None
                        
            # STEP 5: Handle Python Exception Classes
            except ParameterException as e:
                if not silent:
                    logger.error(f"❌ ParameterException: {e}")
                    logger.error("   💡 Check function parameters (address, count, etc.)")
                return None  # Don't retry - parameter error won't fix by retrying
                
            except ConnectionException as e:
                if not silent:
                    logger.error(f"❌ ConnectionException: {e}")
                    logger.error("   💡 Check serial connection and device power")
                if attempt < retries - 1:
                    # Try to reconnect
                    if not silent:
                        logger.info("Attempting to reconnect...")
                    self.connect()
                else:
                    return None
                    
            except ModbusIOException as e:
                if not silent:
                    logger.error(f"❌ ModbusIOException: {e}")
                    logger.error("   💡 Device timeout or no response")
                    logger.error("   💡 Check wiring, termination resistors, and slave ID")
                if attempt < retries - 1:
                    time.sleep(1)
                else:
                    return None
                    
            except InvalidMessageReceivedException as e:
                if not silent:
                    logger.error(f"❌ InvalidMessageReceivedException: {e}")
                    logger.error("   💡 Corrupted response - check CRC, wiring, or interference")
                return None  # Don't retry - data corruption issue
                
            except NoSuchSlaveException as e:
                if not silent:
                    logger.error(f"❌ NoSuchSlaveException: {e}")
                    logger.error(f"   💡 Slave ID {slave} not found on serial network")
                    logger.error("   💡 Check if slave ID matches device setting")
                return None  # Don't retry - wrong slave ID
                
            except NotImplementedException as e:
                if not silent:
                    logger.error(f"❌ NotImplementedException: {e}")
                    logger.error("   💡 Feature not implemented in this PyModbus version")
                return None
                
            except ModbusException as e:
                if not silent:
                    logger.error(f"❌ General ModbusException: {e}")
                if attempt < retries - 1:
                    time.sleep(1)
                else:
                    return None
                    
            except Exception as e:
                if not silent:
                    logger.error(f"❌ Unexpected Python exception: {type(e).__name__}: {e}")
                return None
        
        if not silent:
            logger.error(f"❌ All {retries} attempts failed for address {address} on slave {slave}")
        return None
    
    def write_single_register(
        self,
        address: int,
        value: int,
        slave: int = 1,
        retries: int = 2
    ) -> bool:
        """
        Write a single register with complete exception handling for serial
        """
        
        try:
            logger.debug(f"Writing value {value} to address {address} on slave {slave}")
            
            result = self.client.write_register(
                address=address,
                value=value,
                slave=slave  # Critical for serial
            )
            
            if isinstance(result, ExceptionResponse):
                error_code = result.exception_code
                #error_desc = ModbusExceptions.decode(error_code)
                error_desc = get_exception_description(error_code)
                logger.error(f"❌ Device error while writing: {error_desc} (Code {error_code})")
                return False
                
            elif result.isError():
                logger.error(f"❌ Library error while writing: {result}")
                return False
                
            else:
                logger.info(f"✅ Successfully wrote value {value} to address {address} on slave {slave}")
                return True
                
        except ParameterException as e:
            logger.error(f"❌ ParameterException: {e}")
            return False
        except ModbusException as e:
            logger.error(f"❌ ModbusException: {e}")
            return False
        except Exception as e:
            logger.error(f"❌ Unexpected error: {e}")
            return False
    
    def read_input_registers(
        self,
        address: int,
        count: int = 1,
        slave: int = 1
    ) -> Optional[List[int]]:
        """
        Read input registers (read-only) with exception handling
        """
        try:
            result = self.client.read_input_registers(
                address=address,
                count=count,
                slave=slave
            )
            
            if isinstance(result, ExceptionResponse):
                error_code = result.exception_code
                #error_desc = ModbusExceptions.decode(error_code)
                error_desc = get_exception_description(error_code)
                logger.error(f"❌ Device error reading input registers: {error_desc}")
                return None
            elif result.isError():
                logger.error(f"❌ Library error: {result}")
                return None
            else:
                return result.registers
                
        except Exception as e:
            logger.error(f"❌ Error reading input registers: {e}")
            return None
    
    def read_coils(
        self,
        address: int,
        count: int = 1,
        slave: int = 1
    ) -> Optional[List[bool]]:
        """
        Read coils (discrete outputs) with exception handling
        """
        try:
            result = self.client.read_coils(
                address=address,
                count=count,
                slave=slave
            )
            
            if isinstance(result, ExceptionResponse):
                error_code = result.exception_code
                #error_desc = ModbusExceptions.decode(error_code)
                error_desc = get_exception_description(error_code)
                logger.error(f"❌ Device error reading coils: {error_desc}")
                return None
            elif result.isError():
                logger.error(f"❌ Library error: {result}")
                return None
            else:
                return result.bits
                
        except Exception as e:
            logger.error(f"❌ Error reading coils: {e}")
            return None


def test_serial_ports():
    """Utility function to test and find working serial ports"""
    import serial
    
    common_ports = ['COM1', 'COM2', 'COM3', 'COM4', 'COM5', 'COM6', 'COM7', 'COM8']
    common_baudrates = [9600, 19200, 38400, 57600, 115200]
    
    logger.info("Scanning for available serial ports...")
    
    for port in common_ports:
        for baud in common_baudrates:
            try:
                ser = serial.Serial(port, baudrate=baud, timeout=1)
                logger.info(f"✅ Found {port} at {baud} baud")
                ser.close()
            except:
                pass


def main():
    """
    Example usage of the ModbusExceptionHandler for SERIAL communication
    """
    
    # Configuration for COM6 serial connection
    config = {
        'port': '/tmp/vmodem2',           # Change to your serial port
        'baudrate': 9600,          # Match your device's baudrate
        'bytesize': 8,              # Usually 8
        'parity': 'N',               # Usually 'N' (none)
        'stopbits': 1,               # Usually 1
        'timeout': 3,                 # Read timeout in seconds
        'method': 'rtu'               # Usually 'rtu' for most devices
    }
    
    logger.info("="*60)
    logger.info("MODBUS SERIAL EXCEPTION HANDLING EXAMPLE")
    logger.info("="*60)
    logger.info(f"Configuration:")
    for key, value in config.items():
        logger.info(f"  {key}: {value}")
    logger.info("="*60)
    
    # Initialize handler with serial configuration
    handler = ModbusExceptionHandler(**config)
    
    # Optional: List available ports
    # handler.list_available_ports()
    
    try:
        # Connect to device via serial
        if not handler.connect(retries=1):
            logger.error("Failed to connect. Exiting.")
            logger.error("💡 Troubleshooting tips:")
            logger.error("   - Check if device is powered on")
            logger.error("   - Verify COM port number (try 'test_serial_ports()')")
            logger.error("   - Check baudrate settings match device")
            logger.error("   - Verify wiring (TX/RX/GND connections)")
            logger.error("   - Check if another program is using the COM port")
            return
        
        # Example 1: Read valid address from slave 1
        logger.info("\n" + "="*50)
        logger.info("Example 1: Reading valid address from slave 1")
        values = handler.read_holding_registers(address=0, count=2, slave=1)
        if values:
            logger.info(f"Register values: {values}")
        
        # Example 2: Read invalid address (should get Exception Code 2)
        logger.info("\n" + "="*50)
        logger.info("Example 2: Reading invalid address (should get Exception Code 2)")
        values = handler.read_holding_registers(address=9999, count=1, slave=1)
        
        # Example 3: Write to register
        logger.info("\n" + "="*50)
        logger.info("Example 3: Writing to register")
        success = handler.write_single_register(address=0, value=123, slave=1)
        if success:
            logger.info("Write successful")
        
        # Example 4: Read with wrong slave ID (NoSuchSlaveException)
        logger.info("\n" + "="*50)
        logger.info("Example 4: Reading from non-existent slave (should get NoSuchSlaveException)")
        values = handler.read_holding_registers(address=0, count=1, slave=99)
        
        # Example 5: Read input registers
        logger.info("\n" + "="*50)
        logger.info("Example 5: Reading input registers")
        values = handler.read_input_registers(address=0, count=2, slave=1)
        if values:
            logger.info(f"Input register values: {values}")
        
        # Example 6: Read coils
        logger.info("\n" + "="*50)
        logger.info("Example 6: Reading coils")
        values = handler.read_coils(address=0, count=4, slave=1)
        if values:
            logger.info(f"Coil values: {values}")
        
    except KeyboardInterrupt:
        logger.info("\n⚠️ Interrupted by user")
    except Exception as e:
        logger.error(f"Unexpected error in main: {e}")
    finally:
        # Always disconnect
        handler.disconnect()
        logger.info("\n" + "="*50)
        logger.info("Program finished")


if __name__ == "__main__":
    main()