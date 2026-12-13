import app from "./src/app.js"
import dotenv from "dotenv"
dotenv.config();
import connectdb from "./src/config/db.js";


const PORT = process.env.PORT || 3000;

connectdb().then(() => {
  app.listen(PORT, () => console.log(`server is running at ${PORT}`));
}).catch(() => process.exit(1));
