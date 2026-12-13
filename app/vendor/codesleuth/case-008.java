public class OrbitalCalculator {
    public static long calculateOrbitalPeriod(int semiMajorAxisKm) {
        // Kepler's third law simplified for LEO estimation
        // T = 2 * PI * sqrt(a^3 / GM)
        // Using simplified integer approximation
        int GM = 398600; // km^3/s^2
        int aCubed = semiMajorAxisKm * semiMajorAxisKm * semiMajorAxisKm;
        return (long) (2 * Math.PI * Math.sqrt((double)aCubed / GM));
    }
    
    public static void main(String[] args) {
        // ISS orbit: ~6771 km semi-major axis
        System.out.println("ISS Period (seconds): " + calculateOrbitalPeriod(6771));
        // Expected: ~5560 seconds (92.7 minutes)
    }
}