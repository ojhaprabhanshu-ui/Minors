import mongoose from "mongoose";
import dns from "node:dns";
import dotenv  from "dotenv";
dotenv.config()

const connectdb = async ()=>{
    try {
        if (!process.env.MONGO_URI) throw new Error("MONGO_URI is not configured");
        try {
            await mongoose.connect(process.env.MONGO_URI);
        } catch (error) {
            const isSrvDnsFailure = process.env.MONGO_URI.startsWith("mongodb+srv://")
                && /querySrv (ECONNREFUSED|ETIMEOUT|SERVFAIL)/i.test(error.message || "");
            if (!isSrvDnsFailure) throw error;

            // Some local DNS resolvers refuse SRV queries even when ordinary
            // lookups work. Retry Atlas discovery through configurable public DNS.
            const dnsServers = (process.env.MONGO_DNS_SERVERS || "8.8.8.8,1.1.1.1")
                .split(",").map((server) => server.trim()).filter(Boolean);
            console.warn("MongoDB SRV lookup failed with the system DNS resolver; retrying with configured DNS resolvers.");
            dns.setServers(dnsServers);
            await mongoose.connect(process.env.MONGO_URI);
        }
        console.log("mongodb connected");
        
    } catch (error) {
        console.error("MongoDB connection failed:", error.message);
        throw error;
    }
}

export default connectdb;
