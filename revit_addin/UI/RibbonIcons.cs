using System;
using System.IO;
using System.Reflection;
using System.Windows.Media;
using System.Windows.Media.Imaging;

namespace IntentImpactBridge.UI
{
    /// <summary>Loads the ribbon icons embedded from Resources\*.png. A missing icon gives null, never an error.</summary>
    internal static class RibbonIcons
    {
        /// <summary>name is launch, baseline, stop or scope; size is 16 or 32.</summary>
        public static ImageSource Load(string name, int size)
        {
            string resource = "IntentImpactBridge.Resources." + name + "_" + size + ".png";
            try
            {
                using (Stream stream = Assembly.GetExecutingAssembly().GetManifestResourceStream(resource))
                {
                    if (stream == null) return null;
                    var image = new BitmapImage();
                    image.BeginInit();
                    image.StreamSource = stream;
                    image.CacheOption = BitmapCacheOption.OnLoad;   // read now, so the stream can close
                    image.EndInit();
                    image.Freeze();
                    return image;
                }
            }
            catch (Exception) { return null; }   // the button still works with text only
        }
    }
}
